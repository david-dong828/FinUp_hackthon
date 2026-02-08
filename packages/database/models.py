"""SQLAlchemy database models for FinUp."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class User(Base):
    """Database model for user accounts."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(36),
        unique=True,
        index=True,
        default=lambda: str(uuid.uuid4()),
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    runs: Mapped[list["AgentRunDB"]] = relationship("AgentRunDB", back_populates="user")

    def to_dict(self) -> dict[str, Any]:
        """Convert model to dictionary (excluding password)."""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "name": self.name,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AgentRunDB(Base):
    """Database model for agent pipeline runs."""

    __tablename__ = "agent_runs"

    # Primary key
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(36),
        unique=True,
        index=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Run metadata
    run_type: Mapped[str] = mapped_column(String(50), default="full")
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.user_id"),
        nullable=True,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        index=True,
    )

    # Relationship to user
    user: Mapped[Optional["User"]] = relationship("User", back_populates="runs")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Inputs (stored as JSON)
    input_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    # Outputs (stored as JSON)
    spend_summary: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    readiness_result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    savings_suggestions: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
    )
    education_response: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    final_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    model_name: Mapped[str] = mapped_column(String(100), default="")
    version_tag: Mapped[str] = mapped_column(String(50), default="mvp", index=True)
    risk_flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    trace_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Evaluation scores
    scores: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)

    # Error tracking
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_step: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    def to_dict(self) -> dict[str, Any]:
        """Convert model to dictionary."""
        return {
            "run_id": self.run_id,
            "run_type": self.run_type,
            "user_id": self.user_id,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "input_summary": self.input_summary,
            "spend_summary": self.spend_summary,
            "readiness_result": self.readiness_result,
            "savings_suggestions": self.savings_suggestions,
            "education_response": self.education_response,
            "final_response": self.final_response,
            "model_name": self.model_name,
            "version_tag": self.version_tag,
            "risk_flags": self.risk_flags,
            "trace_id": self.trace_id,
            "scores": self.scores,
            "error": self.error,
            "error_step": self.error_step,
        }

    @classmethod
    def from_agent_run(cls, run: "AgentRun") -> "AgentRunDB":
        """Create database model from AgentRun Pydantic model."""
        from packages.core.models.run import AgentRun
        from packages.observability.storage import RunStorage

        # Use the same conversion logic as RunStorage
        storage = RunStorage()
        run_dict = storage._convert_for_json(run.model_dump())

        return cls(
            run_id=run_dict["run_id"],
            run_type=run_dict["run_type"],
            user_id=run_dict.get("user_id"),
            started_at=datetime.fromisoformat(run_dict["started_at"])
            if isinstance(run_dict["started_at"], str)
            else run_dict["started_at"],
            completed_at=datetime.fromisoformat(run_dict["completed_at"])
            if run_dict.get("completed_at") and isinstance(run_dict["completed_at"], str)
            else run_dict.get("completed_at"),
            input_summary=run_dict.get("input_summary", {}),
            spend_summary=run_dict.get("spend_summary"),
            readiness_result=run_dict.get("readiness_result"),
            savings_suggestions=run_dict.get("savings_suggestions"),
            education_response=run_dict.get("education_response"),
            final_response=run_dict.get("final_response"),
            model_name=run_dict.get("model_name", ""),
            version_tag=run_dict.get("version_tag", "mvp"),
            risk_flags=run_dict.get("risk_flags", []),
            trace_id=run_dict.get("trace_id"),
            scores=run_dict.get("scores", {}),
            error=run_dict.get("error"),
            error_step=run_dict.get("error_step"),
        )


class UserFeedback(Base):
    """Database model for user feedback on runs."""

    __tablename__ = "user_feedback"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    rating: Mapped[Optional[int]] = mapped_column(nullable=True)  # 1-5 stars
    feedback_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict[str, Any]:
        """Convert model to dictionary."""
        return {
            "id": self.id,
            "run_id": self.run_id,
            "rating": self.rating,
            "feedback_text": self.feedback_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
