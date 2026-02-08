from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import get_db, get_llm_provider, get_tracer, get_version_tag
from apps.api.schemas.responses import (
    EducationModuleResponse,
    EducationResponse,
    ErrorResponse,
)
from packages.agents.education_agent import InvestmentEducationAgent
from packages.agents.base import AgentContext
from packages.core.models.education import EducationTopic
from packages.core.models.readiness import ReadinessFactors, ReadinessLevel, ReadinessResult
from packages.database.repository import RunRepository

router = APIRouter(prefix="/education", tags=["education"])


@router.get(
    "",
    response_model=EducationResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
async def get_education_content(
    run_id: Optional[str] = Query(None, description="Run ID to get readiness context from"),
    topic: Optional[str] = Query(None, description="Specific topic to request"),
    level: Optional[str] = Query(None, description="Override readiness level (red/yellow/green)"),
    db: Session = Depends(get_db),
):
    """
    Get education content based on readiness level.

    Either provide a run_id to use the readiness from a previous analysis,
    or provide a level directly to get content for that level.
    """
    # Determine readiness level
    readiness_result = None

    if run_id:
        # Load from previous run using database
        repository = RunRepository(db)
        run = repository.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        if run.get("readiness_result"):
            rr = run["readiness_result"]
            level_str = rr.get("level", "red")
            # Build factors from stored data or use defaults
            factors_data = rr.get("factors", {})
            from decimal import Decimal
            factors = ReadinessFactors(
                has_emergency_fund=factors_data.get("has_emergency_fund", False),
                emergency_fund_months=factors_data.get("emergency_fund_months", 0),
                monthly_surplus=Decimal(str(factors_data.get("monthly_surplus", 0))),
                monthly_expenses=Decimal(str(factors_data.get("monthly_expenses", 1000))),
                cashflow_stability=factors_data.get("cashflow_stability", 0.5),
            )
            readiness_result = ReadinessResult(
                level=ReadinessLevel(level_str),
                score=rr.get("score", 0),
                reasoning=rr.get("reasoning", ""),
                factors=factors,
                recommendations=rr.get("recommendations", []),
                warnings=rr.get("warnings", []),
            )

    # Create default factors for direct level access
    def create_default_factors() -> ReadinessFactors:
        from decimal import Decimal
        return ReadinessFactors(
            has_emergency_fund=False,
            emergency_fund_months=0,
            monthly_surplus=Decimal("0"),
            monthly_expenses=Decimal("1000"),
            cashflow_stability=0.5,
        )

    if level and not readiness_result:
        # Use provided level
        try:
            readiness_level = ReadinessLevel(level.lower())
            readiness_result = ReadinessResult(
                level=readiness_level,
                score=50,
                reasoning="Level provided directly",
                factors=create_default_factors(),
                recommendations=[],
                warnings=[],
            )
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid level: {level}. Must be red, yellow, or green",
            )

    if not readiness_result:
        # Default to red (most restrictive)
        readiness_result = ReadinessResult(
            level=ReadinessLevel.RED,
            score=0,
            reasoning="No readiness context provided, defaulting to red",
            factors=create_default_factors(),
            recommendations=["Complete a full analysis to unlock more content"],
            warnings=[],
        )

    # Get education content
    llm = get_llm_provider()
    tracer = get_tracer()

    context = AgentContext(
        transactions=[],
        readiness_result=readiness_result,
        version_tag=get_version_tag(),
    )

    education_agent = InvestmentEducationAgent(llm, tracer)

    try:
        result = await education_agent.execute(
            readiness_result=readiness_result,
            context=context,
            requested_topic=topic,
        )

        return EducationResponse(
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
                for module in result.available_modules
            ],
            blocked_topics=[t.value for t in result.blocked_topics],
            blocking_reason=result.blocking_reason,
            readiness_level=readiness_result.level.value,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Education generation error: {str(e)}",
        )


@router.get(
    "/topics",
    response_model=list[str],
)
async def list_topics():
    """List all available education topics."""
    return [topic.value for topic in EducationTopic]
