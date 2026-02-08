import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentRun(BaseModel):
    """Record of a complete agent pipeline run."""

    run_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    run_type: str = Field(
        default="full",
        description="Type of run: full, spending_only, readiness_only, education_only"
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Optional user identifier (for multi-user scenarios)"
    )
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    # Inputs
    input_summary: dict[str, Any] = Field(
        default_factory=dict,
        description="Summary of input data (transaction count, date range, etc.)"
    )

    # Outputs
    spend_summary: Optional[dict[str, Any]] = None
    readiness_result: Optional[dict[str, Any]] = None
    savings_suggestions: Optional[list[dict[str, Any]]] = None
    education_response: Optional[dict[str, Any]] = None
    final_response: Optional[str] = Field(
        default=None,
        description="Final formatted response to user"
    )

    # Metadata
    model_name: str = ""
    version_tag: str = Field(default="mvp", description="Version tag for tracking")
    risk_flags: list[str] = Field(
        default_factory=list,
        description="Flags raised by the risk/ethics guard"
    )
    trace_id: Optional[str] = Field(
        default=None,
        description="Opik/Comet trace ID for this run"
    )

    # Evaluation scores (filled post-run by evaluators)
    scores: dict[str, float] = Field(
        default_factory=dict,
        description="Evaluation scores: clarity, actionability, consistency, safety"
    )

    # Error tracking
    error: Optional[str] = None
    error_step: Optional[str] = None

    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate run duration in seconds."""
        if self.completed_at is None:
            return None
        return (self.completed_at - self.started_at).total_seconds()

    @property
    def is_successful(self) -> bool:
        """Check if run completed without errors."""
        return self.error is None and self.completed_at is not None

    def mark_complete(self) -> None:
        """Mark the run as complete."""
        self.completed_at = datetime.utcnow()

    def set_error(self, error: str, step: Optional[str] = None) -> None:
        """Record an error that occurred during the run."""
        self.error = error
        self.error_step = step
        self.mark_complete()
