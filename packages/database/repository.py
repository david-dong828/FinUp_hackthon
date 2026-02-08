"""Database repository for run storage and retrieval."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from packages.core.models.run import AgentRun
from packages.database.models import AgentRunDB, UserFeedback


class RunRepository:
    """Repository for managing agent runs in the database."""

    def __init__(self, db: Session):
        """
        Initialize repository with database session.

        Args:
            db: SQLAlchemy session
        """
        self.db = db

    def save_run(self, run: AgentRun) -> AgentRunDB:
        """
        Save an agent run to the database.

        Args:
            run: AgentRun Pydantic model

        Returns:
            Created database record
        """
        db_run = AgentRunDB.from_agent_run(run)
        self.db.add(db_run)
        self.db.commit()
        self.db.refresh(db_run)
        return db_run

    def get_run(self, run_id: str) -> Optional[dict[str, Any]]:
        """
        Get a specific run by ID.

        Args:
            run_id: The run ID to find

        Returns:
            Run dictionary or None if not found
        """
        db_run = self.db.query(AgentRunDB).filter(
            AgentRunDB.run_id == run_id
        ).first()

        if db_run:
            return db_run.to_dict()
        return None

    def load_runs(
        self,
        limit: Optional[int] = None,
        run_type: Optional[str] = None,
        version_tag: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Load runs from the database.

        Args:
            limit: Maximum number of runs to return
            run_type: Filter by run type
            version_tag: Filter by version tag
            user_id: Filter by user ID

        Returns:
            List of run dictionaries
        """
        query = self.db.query(AgentRunDB)

        # Apply filters
        if run_type:
            query = query.filter(AgentRunDB.run_type == run_type)
        if version_tag:
            query = query.filter(AgentRunDB.version_tag == version_tag)
        if user_id:
            query = query.filter(AgentRunDB.user_id == user_id)

        # Order by most recent first
        query = query.order_by(desc(AgentRunDB.started_at))

        # Apply limit
        if limit:
            query = query.limit(limit)

        return [run.to_dict() for run in query.all()]

    def get_stats(
        self,
        version_tag: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Get statistics about stored runs.

        Args:
            version_tag: Optional filter by version
            user_id: Optional filter by user

        Returns:
            Dictionary with run statistics
        """
        runs = self.load_runs(version_tag=version_tag, user_id=user_id)

        if not runs:
            return {
                "total_runs": 0,
                "successful_runs": 0,
                "failed_runs": 0,
                "avg_duration": None,
                "avg_scores": {},
                "run_types": {},
                "versions": {},
            }

        successful = [r for r in runs if r.get("error") is None]
        failed = [r for r in runs if r.get("error") is not None]

        # Calculate average duration
        durations = []
        for r in successful:
            if r.get("started_at") and r.get("completed_at"):
                try:
                    start = datetime.fromisoformat(r["started_at"])
                    end = datetime.fromisoformat(r["completed_at"])
                    durations.append((end - start).total_seconds())
                except (ValueError, TypeError):
                    continue

        avg_duration = sum(durations) / len(durations) if durations else None

        # Get score averages
        score_sums: dict[str, list[float]] = {}
        for r in successful:
            for score_name, score_value in r.get("scores", {}).items():
                if score_name not in score_sums:
                    score_sums[score_name] = []
                score_sums[score_name].append(score_value)

        avg_scores = {
            name: sum(values) / len(values)
            for name, values in score_sums.items()
            if values
        }

        return {
            "total_runs": len(runs),
            "successful_runs": len(successful),
            "failed_runs": len(failed),
            "avg_duration": avg_duration,
            "avg_scores": avg_scores,
            "run_types": self._count_by_field(runs, "run_type"),
            "versions": self._count_by_field(runs, "version_tag"),
        }

    def delete_run(self, run_id: str) -> bool:
        """
        Delete a run by ID.

        Args:
            run_id: The run ID to delete

        Returns:
            True if deleted, False if not found
        """
        result = self.db.query(AgentRunDB).filter(
            AgentRunDB.run_id == run_id
        ).delete()
        self.db.commit()
        return result > 0

    def get_runs_by_user(
        self,
        user_id: str,
        limit: int = 10,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """
        Get runs for a specific user with pagination.

        Args:
            user_id: The user ID to filter by
            limit: Maximum number of runs to return
            offset: Number of runs to skip

        Returns:
            List of run dictionaries
        """
        query = (
            self.db.query(AgentRunDB)
            .filter(AgentRunDB.user_id == user_id)
            .order_by(desc(AgentRunDB.started_at))
            .offset(offset)
            .limit(limit)
        )

        return [run.to_dict() for run in query.all()]

    def count_runs_by_user(self, user_id: str) -> int:
        """
        Count total runs for a specific user.

        Args:
            user_id: The user ID to count runs for

        Returns:
            Total number of runs
        """
        return (
            self.db.query(AgentRunDB)
            .filter(AgentRunDB.user_id == user_id)
            .count()
        )

    def _count_by_field(
        self,
        runs: list[dict[str, Any]],
        field: str,
    ) -> dict[str, int]:
        """Count runs by a specific field value."""
        counts: dict[str, int] = {}
        for r in runs:
            value = r.get(field, "unknown")
            counts[value] = counts.get(value, 0) + 1
        return counts


class FeedbackRepository:
    """Repository for managing user feedback."""

    def __init__(self, db: Session):
        """
        Initialize repository with database session.

        Args:
            db: SQLAlchemy session
        """
        self.db = db

    def save_feedback(
        self,
        run_id: str,
        rating: Optional[int] = None,
        feedback_text: Optional[str] = None,
    ) -> UserFeedback:
        """
        Save user feedback for a run.

        Args:
            run_id: The run ID to attach feedback to
            rating: Optional 1-5 star rating
            feedback_text: Optional text feedback

        Returns:
            Created feedback record
        """
        feedback = UserFeedback(
            run_id=run_id,
            rating=rating,
            feedback_text=feedback_text,
        )
        self.db.add(feedback)
        self.db.commit()
        self.db.refresh(feedback)
        return feedback

    def get_feedback_for_run(self, run_id: str) -> list[dict[str, Any]]:
        """
        Get all feedback for a specific run.

        Args:
            run_id: The run ID

        Returns:
            List of feedback dictionaries
        """
        feedbacks = self.db.query(UserFeedback).filter(
            UserFeedback.run_id == run_id
        ).order_by(desc(UserFeedback.created_at)).all()

        return [f.to_dict() for f in feedbacks]
