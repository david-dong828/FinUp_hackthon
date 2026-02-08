"""Database-backed run storage for the orchestrator.

This module provides a RunStorage-compatible class that stores runs
in the database instead of JSONL files.
"""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from packages.core.models.run import AgentRun
from packages.database.models import AgentRunDB
from packages.database.repository import RunRepository


class DatabaseRunStorage:
    """
    Database-backed storage that implements the same interface as RunStorage.

    This allows the orchestrator to save runs to a database instead of JSONL.
    """

    def __init__(self, db: Session):
        """
        Initialize with database session.

        Args:
            db: SQLAlchemy session
        """
        self.db = db
        self.repository = RunRepository(db)

    def save_run(self, run: AgentRun) -> None:
        """
        Save a run to the database.

        Args:
            run: AgentRun to save
        """
        self.repository.save_run(run)

    def load_runs(
        self,
        limit: Optional[int] = None,
        run_type: Optional[str] = None,
        version_tag: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Load runs from the database.

        Args:
            limit: Maximum number of runs to return
            run_type: Filter by run type
            version_tag: Filter by version tag

        Returns:
            List of run dictionaries
        """
        return self.repository.load_runs(
            limit=limit,
            run_type=run_type,
            version_tag=version_tag,
        )

    def get_run(self, run_id: str) -> Optional[dict[str, Any]]:
        """
        Get a specific run by ID.

        Args:
            run_id: The run ID to find

        Returns:
            Run dictionary or None if not found
        """
        return self.repository.get_run(run_id)

    def get_stats(self) -> dict[str, Any]:
        """
        Get statistics about stored runs.

        Returns:
            Dictionary with run statistics
        """
        return self.repository.get_stats()

    def clear(self) -> None:
        """Clear all stored runs (use with caution!)."""
        # Delete all runs from database
        self.db.query(AgentRunDB).delete()
        self.db.commit()
