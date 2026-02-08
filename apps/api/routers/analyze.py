import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from apps.api.auth import get_current_user
from apps.api.dependencies import get_db, get_llm_provider, get_tracer, get_version_tag
from packages.database.models import User
from apps.api.schemas.responses import (
    AnalyzeResponse,
    CategoryBreakdownResponse,
    EducationModuleResponse,
    EducationResponse,
    ErrorResponse,
    InputSourcesResponse,
    InputValueSource,
    ReadinessResponse,
    SavingsSuggestionResponse,
    ScoresResponse,
    SpendingSummaryResponse,
)
from packages.agents.orchestrator import AgentOrchestrator, OrchestratorConfig
from packages.core.parsers.csv_parser import parse_transactions_from_content
from packages.core.parsers.document_parser import parse_document
from packages.core.models.transaction import Transaction, TransactionCategory
from packages.database.storage import DatabaseRunStorage

router = APIRouter(prefix="/analyze", tags=["analysis"])

# Supported file extensions
SUPPORTED_EXTENSIONS = {
    ".csv": "csv",
    ".pdf": "pdf",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
}


def get_file_type(filename: str) -> tuple[str, str]:
    """
    Get file type from filename.

    Returns:
        Tuple of (extension, type) where type is 'csv', 'pdf', or 'image'
    """
    if not filename:
        raise ValueError("No filename provided")

    filename_lower = filename.lower()
    for ext, file_type in SUPPORTED_EXTENSIONS.items():
        if filename_lower.endswith(ext):
            return ext, file_type

    raise ValueError(
        f"Unsupported file type. Supported: {', '.join(SUPPORTED_EXTENSIONS.keys())}"
    )


@router.post(
    "",
    response_model=AnalyzeResponse,
    responses={
        400: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def analyze_transactions(
    files: list[UploadFile] = File(default=[], description="CSV, PDF, or image files with transactions (multiple allowed)"),
    income: Optional[float] = Form(None, description="Monthly income (manual input)"),
    savings: Optional[float] = Form(None, description="Current savings (manual input)"),
    fixed_costs: Optional[float] = Form(None, description="Monthly fixed costs"),
    manual_transactions: Optional[str] = Form(None, description="JSON array of manual transactions"),
    period_start: Optional[str] = Form(None, description="Analysis period start date (YYYY-MM-DD)"),
    period_end: Optional[str] = Form(None, description="Analysis period end date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    """
    Analyze uploaded transaction files and return comprehensive financial analysis.

    Supports multiple files:
    - CSV files with columns: date, amount, merchant/description, category (optional)
    - PDF bank statements (text or scanned)
    - Images of bank statements (PNG, JPG, etc.)

    Also supports manual_transactions as JSON array with format:
    [{"amount": 50.00, "category": "dining", "subcategory": "Restaurants", "merchant": "Pizza Hut"}]

    Period logic:
    - If period_start/period_end provided, uses those dates
    - Otherwise, derives period from file transactions
    - Manual transactions are distributed within the analysis period

    Income/Savings logic:
    - If manually provided, uses manual values
    - If not provided, attempts to detect from file transactions
    - Response includes `input_sources` showing what values were used and their source
    """
    # Parse period dates if provided
    parsed_period_start: Optional[date] = None
    parsed_period_end: Optional[date] = None

    if period_start:
        try:
            parsed_period_start = datetime.strptime(period_start, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid period_start format. Use YYYY-MM-DD")

    if period_end:
        try:
            parsed_period_end = datetime.strptime(period_end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid period_end format. Use YYYY-MM-DD")

    if parsed_period_start and parsed_period_end and parsed_period_start > parsed_period_end:
        raise HTTPException(status_code=400, detail="period_start must be before period_end")

    # Require at least files OR manual transactions (with period for manual-only)
    has_files = files and len(files) > 0
    has_manual_data = manual_transactions and manual_transactions.strip()

    if not has_files and not has_manual_data:
        raise HTTPException(status_code=400, detail="At least one file or manual transaction is required")

    # If only manual transactions, period is required
    if not has_files and has_manual_data and (not parsed_period_start or not parsed_period_end):
        raise HTTPException(
            status_code=400,
            detail="When using only manual transactions, period_start and period_end are required"
        )

    all_transactions = []
    processed_files = []
    llm = get_llm_provider()

    # Process each file
    if has_files:
        for file in files:
            # Validate file type
            try:
                ext, file_type = get_file_type(file.filename or "")
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"File '{file.filename}': {str(e)}")

            # Check file size (max 10MB for PDFs/images, 5MB for CSV)
            content = await file.read()
            max_size = 10 * 1024 * 1024 if file_type in ["pdf", "image"] else 5 * 1024 * 1024
            if len(content) > max_size:
                raise HTTPException(
                    status_code=400,
                    detail=f"File '{file.filename}' exceeds {max_size // (1024*1024)}MB limit",
                )

            try:
                # Parse based on file type
                if file_type == "csv":
                    content_str = content.decode("utf-8")
                    transactions = parse_transactions_from_content(content_str)
                else:
                    parsed_doc = await parse_document(
                        content=content,
                        filename=file.filename or "",
                        llm_provider=llm,
                    )
                    transactions = parsed_doc.transactions

                if transactions:
                    all_transactions.extend(transactions)
                    processed_files.append(file.filename or "unknown")

            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail=f"File '{file.filename}' must be UTF-8 encoded",
                )
            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"Error parsing '{file.filename}': {str(e)}",
                )

    # Determine analysis period
    # Priority: user-provided > file-derived
    analysis_period_start: date
    analysis_period_end: date

    if parsed_period_start and parsed_period_end:
        # User provided period
        analysis_period_start = parsed_period_start
        analysis_period_end = parsed_period_end
    elif all_transactions:
        # Derive from file transactions
        tx_dates = [t.date for t in all_transactions]
        analysis_period_start = min(tx_dates)
        analysis_period_end = max(tx_dates)
    else:
        # Manual transactions only - period was validated as required earlier
        analysis_period_start = parsed_period_start  # type: ignore
        analysis_period_end = parsed_period_end  # type: ignore

    # Parse and add manual transactions within the analysis period
    if has_manual_data:
        try:
            manual_data = json.loads(manual_transactions)  # type: ignore
            if isinstance(manual_data, list):
                manual_count = len(manual_data)
                for idx, item in enumerate(manual_data):
                    # Distribute manual transactions across the period
                    tx = _create_manual_transaction(
                        item,
                        analysis_period_start,
                        analysis_period_end,
                        idx,
                        manual_count
                    )
                    all_transactions.append(tx)
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid manual_transactions JSON: {str(e)}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid manual transaction: {str(e)}")

    if not all_transactions:
        raise HTTPException(
            status_code=400,
            detail="No valid transactions found. "
                   "Please upload files with readable transaction data or add transactions manually.",
        )

    try:
        # Detect income from file transactions (only from file transactions, not manual ones)
        detected_income = _detect_income_from_transactions(all_transactions)
        detected_savings = _detect_savings_from_transactions(all_transactions)

        # Apply priority: manual > detected
        final_income, income_source = _resolve_input_value(income, detected_income)
        final_savings, savings_source = _resolve_input_value(savings, detected_savings)

        # Build input sources for response
        input_sources = InputSourcesResponse(
            income=InputValueSource(
                value=final_income,
                source=income_source,
                detected_value=detected_income if income_source == "manual" and detected_income else None,
            ),
            savings=InputValueSource(
                value=final_savings,
                source=savings_source,
                detected_value=detected_savings if savings_source == "manual" and detected_savings else None,
            ),
            files_processed=len(processed_files),
            file_names=processed_files,
        )

        # Get dependencies
        tracer = get_tracer()
        version_tag = get_version_tag()

        # Configure orchestrator with database storage
        config = OrchestratorConfig(
            run_spending=True,
            run_readiness=True,
            run_education=True,
            skip_guard=False,
            save_runs=True,
            version_tag=version_tag,
        )

        # Use database storage instead of file storage
        storage = DatabaseRunStorage(db)

        orchestrator = AgentOrchestrator(
            llm=llm,
            tracer=tracer,
            config=config,
            storage=storage,
        )

        # Run analysis
        result = await orchestrator.run(
            transactions=all_transactions,
            user_income=Decimal(str(final_income)) if final_income else None,
            user_savings=Decimal(str(final_savings)) if final_savings else None,
            user_fixed_costs=Decimal(str(fixed_costs)) if fixed_costs else None,
            user_id=current_user.user_id if current_user else None,
        )

        if not result.success:
            raise HTTPException(
                status_code=500,
                detail=result.error or "Analysis failed",
            )

        # Build response with input sources
        return _build_response(result, input_sources)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Analysis error: {str(e)}",
        )


def _create_manual_transaction(
    item: dict,
    period_start: date,
    period_end: date,
    index: int = 0,
    total_count: int = 1,
) -> Transaction:
    """
    Create a Transaction object from manual transaction input.

    Args:
        item: Dict with keys: amount, category, subcategory (optional), merchant
        period_start: Start of the analysis period
        period_end: End of the analysis period
        index: Index of this transaction in the batch (for date distribution)
        total_count: Total number of manual transactions (for date distribution)

    Returns:
        Transaction object
    """
    amount = item.get("amount")
    if amount is None:
        raise ValueError("Manual transaction must have 'amount'")

    category_str = item.get("category", "other")
    merchant = item.get("merchant") or item.get("subcategory") or "Manual Entry"

    # Map category string to TransactionCategory enum
    try:
        category = TransactionCategory(category_str)
    except ValueError:
        category = TransactionCategory.OTHER

    # Expenses should be negative amounts
    amount_decimal = Decimal(str(amount))
    if amount_decimal > 0:
        # Manual transactions are assumed to be expenses (negative)
        amount_decimal = -amount_decimal

    # Distribute manual transactions across the analysis period
    # This ensures they don't skew the period calculation
    from datetime import timedelta
    period_days = (period_end - period_start).days
    if total_count > 1 and period_days > 0:
        # Spread transactions evenly across the period
        day_offset = int((period_days * index) / (total_count - 1)) if total_count > 1 else period_days // 2
        transaction_date = period_start + timedelta(days=day_offset)
    else:
        # Single transaction - place in middle of period
        transaction_date = period_start + timedelta(days=period_days // 2)

    return Transaction(
        date=transaction_date,
        amount=amount_decimal,
        merchant=merchant,
        description=item.get("subcategory"),
        category=category,
        is_recurring=False,
    )


def _detect_income_from_transactions(transactions: list) -> Optional[float]:
    """
    Detect monthly income from transaction data.

    Looks for transactions categorized as INCOME and calculates monthly average.
    """
    income_transactions = [
        t for t in transactions
        if t.category == TransactionCategory.INCOME or t.amount > 0
    ]

    if not income_transactions:
        return None

    # Sum all income
    total_income = sum(float(t.amount) for t in income_transactions if t.amount > 0)

    if total_income <= 0:
        return None

    # Calculate period in days
    dates = [t.date for t in transactions]
    if len(dates) < 2:
        return total_income  # Assume it's monthly if only one transaction

    period_days = (max(dates) - min(dates)).days + 1

    # Annualize and convert to monthly
    if period_days < 28:
        # Short period - assume the income shown is monthly
        return total_income
    else:
        # Scale to monthly
        monthly_income = (total_income / period_days) * 30
        return round(monthly_income, 2)


def _detect_savings_from_transactions(transactions: list) -> Optional[float]:
    """
    Attempt to detect savings from transaction data.

    Looks for transfers to savings accounts. This is less reliable than income detection.
    """
    # Look for savings-related transactions
    savings_keywords = ["savings", "save", "investment", "transfer to savings", "deposit"]

    savings_transactions = [
        t for t in transactions
        if t.category == TransactionCategory.SAVINGS or
        (t.merchant and any(kw in t.merchant.lower() for kw in savings_keywords)) or
        (t.description and any(kw in t.description.lower() for kw in savings_keywords))
    ]

    if not savings_transactions:
        return None

    # Sum savings transactions (these might be negative if showing outflow to savings)
    total = sum(abs(float(t.amount)) for t in savings_transactions)

    return round(total, 2) if total > 0 else None


def _resolve_input_value(
    manual_value: Optional[float],
    detected_value: Optional[float],
) -> tuple[Optional[float], str]:
    """
    Resolve which value to use based on priority.

    Priority: manual > detected > none

    Returns:
        Tuple of (final_value, source_string)
    """
    if manual_value is not None:
        return manual_value, "manual"
    elif detected_value is not None:
        return detected_value, "detected_from_file"
    else:
        return None, "none"


def _build_response(result, input_sources: Optional[InputSourcesResponse] = None) -> AnalyzeResponse:
    """Build API response from orchestrator result."""
    context = result.context
    run = result.run

    # Build spending summary
    spend_summary = context.spend_summary
    spending_response = SpendingSummaryResponse(
        period_start=str(spend_summary.period_start),
        period_end=str(spend_summary.period_end),
        total_income=float(spend_summary.total_income),
        total_expenses=float(spend_summary.total_expenses),
        net_cashflow=float(spend_summary.net_cashflow),
        category_breakdown=[
            CategoryBreakdownResponse(
                category=cat.category.value,
                total_amount=float(cat.total_amount),
                transaction_count=cat.transaction_count,
                percentage_of_spending=cat.percentage_of_spending,
            )
            for cat in spend_summary.category_breakdown
        ],
        top_merchants=[
            (merchant, float(amount))
            for merchant, amount in spend_summary.top_merchants
        ],
        daily_average_spending=float(spend_summary.daily_average_spending),
        transaction_count=spend_summary.transaction_count,
    )

    # Build savings suggestions
    savings_suggestions = []
    if context.savings_analysis and context.savings_analysis.suggestions:
        for suggestion in context.savings_analysis.suggestions:
            savings_suggestions.append(
                SavingsSuggestionResponse(
                    title=suggestion.title,
                    description=suggestion.description,
                    estimated_monthly_savings=float(suggestion.estimated_monthly_savings),
                    estimated_annual_savings=float(suggestion.estimated_annual_savings),
                    priority=suggestion.priority.value,
                    difficulty=suggestion.difficulty,
                    category=suggestion.category.value if suggestion.category else None,
                    action_steps=suggestion.action_steps,
                )
            )

    # Build readiness response
    readiness = context.readiness_result
    readiness_response = ReadinessResponse(
        level=readiness.level.value,
        score=readiness.score,
        reasoning=readiness.reasoning,
        recommendations=readiness.recommendations,
        warnings=readiness.warnings,
        emergency_fund_months=readiness.factors.emergency_fund_months if readiness.factors else None,
    )

    # Build education response
    education = context.education_response
    education_response = EducationResponse(
        available_modules=[
            EducationModuleResponse(
                topic=module.topic.value,
                title=module.title,
                content=module.content,
                difficulty=module.risk_level.value if hasattr(module, 'risk_level') else "medium",
                prerequisites=[p.value if hasattr(p, 'value') else str(p) for p in module.prerequisites],
                key_takeaways=module.key_takeaways,
                warnings=module.warnings,
            )
            for module in education.available_modules
        ],
        blocked_topics=[topic.value for topic in education.blocked_topics],
        blocking_reason=education.blocking_reason,
        readiness_level=readiness.level.value,
    )

    # Build scores response
    scores_response = None
    if run.scores:
        scores_response = ScoresResponse(
            clarity=run.scores.get("clarity"),
            safety=run.scores.get("safety"),
            actionability=run.scores.get("actionability"),
            readiness_compliance=run.scores.get("readiness_compliance"),
        )

    return AnalyzeResponse(
        success=True,
        run_id=run.run_id,
        trace_id=run.trace_id,
        spending_summary=spending_response,
        savings_suggestions=savings_suggestions,
        readiness=readiness_response,
        education=education_response,
        scores=scores_response,
        input_sources=input_sources,
        final_response=run.final_response,
    )
