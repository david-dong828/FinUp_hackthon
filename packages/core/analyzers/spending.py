from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Optional

from packages.core.models.spending import CategoryBreakdown, RecurringCharge, SpendSummary
from packages.core.models.transaction import Transaction, TransactionCategory

from .categorizer import categorize_transactions
from .recurring import detect_recurring_charges


def calculate_spend_summary(
    transactions: list[Transaction],
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
) -> SpendSummary:
    """
    Calculate a comprehensive spending summary from transactions.

    Args:
        transactions: List of transactions to analyze
        period_start: Start of analysis period (defaults to earliest transaction)
        period_end: End of analysis period (defaults to latest transaction)

    Returns:
        Complete spending summary
    """
    if not transactions:
        raise ValueError("No transactions provided")

    # Ensure transactions are categorized
    transactions = categorize_transactions(transactions)

    # Filter to period if specified
    if period_start or period_end:
        start = period_start or min(t.date for t in transactions)
        end = period_end or max(t.date for t in transactions)
        transactions = [t for t in transactions if start <= t.date <= end]

    if not transactions:
        raise ValueError("No transactions in specified period")

    # Calculate period bounds
    actual_start = min(t.date for t in transactions)
    actual_end = max(t.date for t in transactions)
    period_days = (actual_end - actual_start).days + 1

    # Calculate totals
    total_income = sum(t.amount for t in transactions if t.is_income)
    total_expenses = abs(sum(t.amount for t in transactions if t.is_expense))
    net_cashflow = total_income - total_expenses

    # Category breakdown
    category_breakdown = calculate_category_breakdown(
        [t for t in transactions if t.is_expense]
    )

    # Recurring charges
    recurring_charges = detect_recurring_charges(transactions)

    # Top merchants by spend
    top_merchants = calculate_top_merchants(
        [t for t in transactions if t.is_expense],
        limit=10
    )

    # Daily average (expenses only)
    daily_average = total_expenses / period_days if period_days > 0 else Decimal("0")

    return SpendSummary(
        period_start=actual_start,
        period_end=actual_end,
        total_income=total_income,
        total_expenses=total_expenses,
        net_cashflow=net_cashflow,
        category_breakdown=category_breakdown,
        recurring_charges=recurring_charges,
        top_merchants=top_merchants,
        daily_average_spending=Decimal(str(round(float(daily_average), 2))),
        transaction_count=len(transactions),
    )


def calculate_category_breakdown(
    expense_transactions: list[Transaction],
) -> list[CategoryBreakdown]:
    """Calculate spending breakdown by category."""
    category_totals: dict[TransactionCategory, list[Transaction]] = defaultdict(list)

    for t in expense_transactions:
        category = t.category or TransactionCategory.OTHER
        category_totals[category].append(t)

    total_spending = sum(abs(t.amount) for t in expense_transactions)

    breakdowns: list[CategoryBreakdown] = []

    for category, txns in category_totals.items():
        category_total = sum(abs(t.amount) for t in txns)
        count = len(txns)

        percentage = (
            float(category_total / total_spending * 100)
            if total_spending > 0
            else 0.0
        )

        avg_per_txn = category_total / count if count > 0 else Decimal("0")

        breakdown = CategoryBreakdown(
            category=category,
            total_amount=category_total,
            transaction_count=count,
            percentage_of_spending=round(percentage, 1),
            average_per_transaction=Decimal(str(round(float(avg_per_txn), 2))),
        )
        breakdowns.append(breakdown)

    # Sort by total amount (highest first)
    breakdowns.sort(key=lambda b: b.total_amount, reverse=True)

    return breakdowns


def calculate_top_merchants(
    expense_transactions: list[Transaction],
    limit: int = 10,
) -> list[tuple[str, Decimal]]:
    """Calculate top merchants by total spending."""
    merchant_totals: dict[str, Decimal] = defaultdict(Decimal)

    for t in expense_transactions:
        merchant_totals[t.merchant] += abs(t.amount)

    # Sort by total and take top N
    sorted_merchants = sorted(
        merchant_totals.items(),
        key=lambda x: x[1],
        reverse=True
    )

    return sorted_merchants[:limit]


def get_spending_trends(
    transactions: list[Transaction],
    months: int = 3,
) -> dict[TransactionCategory, list[Decimal]]:
    """
    Calculate spending trends over recent months by category.

    Returns dict mapping category to list of monthly totals (most recent last).
    """
    from datetime import timedelta

    if not transactions:
        return {}

    latest_date = max(t.date for t in transactions)

    # Group by month
    monthly_spending: dict[tuple[int, int], dict[TransactionCategory, Decimal]] = defaultdict(
        lambda: defaultdict(Decimal)
    )

    for t in transactions:
        if t.is_expense:
            month_key = (t.date.year, t.date.month)
            category = t.category or TransactionCategory.OTHER
            monthly_spending[month_key][category] += abs(t.amount)

    # Get the last N months
    month_keys = sorted(monthly_spending.keys())[-months:]

    # Build trends dict
    trends: dict[TransactionCategory, list[Decimal]] = defaultdict(list)

    for category in TransactionCategory:
        for month_key in month_keys:
            trends[category].append(monthly_spending[month_key].get(category, Decimal("0")))

    return dict(trends)
