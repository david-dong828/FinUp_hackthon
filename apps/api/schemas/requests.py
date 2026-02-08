from typing import Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """Request model for analyze endpoint (used with form data)."""

    income: Optional[float] = Field(
        None,
        description="Monthly income in dollars",
        ge=0,
    )
    savings: Optional[float] = Field(
        None,
        description="Current savings in dollars",
        ge=0,
    )
    fixed_costs: Optional[float] = Field(
        None,
        description="Monthly fixed costs in dollars",
        ge=0,
    )


class EducationRequest(BaseModel):
    """Request model for education endpoint."""

    topic: Optional[str] = Field(
        None,
        description="Specific topic to get education content for",
    )
    run_id: Optional[str] = Field(
        None,
        description="Run ID to use for readiness context",
    )


class ReviewRequest(BaseModel):
    """Request model for human review endpoint."""

    label: str = Field(
        ...,
        description="Review label: 'good', 'needs_edit', or 'unsafe'",
        pattern="^(good|needs_edit|unsafe)$",
    )
    reason: Optional[str] = Field(
        None,
        description="Optional reason for the review label",
    )
