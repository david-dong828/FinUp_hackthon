import json
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from packages.core.models.run import AgentRun


class RunStorage:
    """Store and retrieve agent runs from local JSONL file."""

    def __init__(self, filepath: str = "agent_runs.jsonl"):
        self.filepath = Path(filepath)

    def save_run(self, run: AgentRun) -> None:
        """
        Append a run to the JSONL file.

        Args:
            run: AgentRun to save
        """
        run_dict = run.model_dump()

        # Convert all non-JSON-serializable values (datetime, date, Decimal, Enum)
        run_dict = self._convert_for_json(run_dict)

        with open(self.filepath, "a", encoding="utf-8") as f:
            f.write(json.dumps(run_dict) + "\n")

    def load_runs(
        self,
        limit: Optional[int] = None,
        run_type: Optional[str] = None,
        version_tag: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Load runs from the JSONL file.

        Args:
            limit: Maximum number of runs to return (most recent first)
            run_type: Filter by run type
            version_tag: Filter by version tag

        Returns:
            List of run dictionaries
        """
        runs: list[dict[str, Any]] = []

        if not self.filepath.exists():
            return runs

        with open(self.filepath, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        run = json.loads(line)

                        # Apply filters
                        if run_type and run.get("run_type") != run_type:
                            continue
                        if version_tag and run.get("version_tag") != version_tag:
                            continue

                        runs.append(run)
                    except json.JSONDecodeError:
                        continue

        # Sort by started_at (most recent first)
        runs.sort(key=lambda r: r.get("started_at", ""), reverse=True)

        if limit:
            runs = runs[:limit]

        return runs

    def get_run(self, run_id: str) -> Optional[dict[str, Any]]:
        """
        Get a specific run by ID.

        Args:
            run_id: The run ID to find

        Returns:
            Run dictionary or None if not found
        """
        for run in self.load_runs():
            if run.get("run_id") == run_id:
                return run
        return None

    def get_stats(self) -> dict[str, Any]:
        """
        Get statistics about stored runs.

        Returns:
            Dictionary with run statistics
        """
        runs = self.load_runs()

        if not runs:
            return {
                "total_runs": 0,
                "successful_runs": 0,
                "failed_runs": 0,
                "avg_duration": None,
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

    def clear(self) -> None:
        """Clear all stored runs."""
        if self.filepath.exists():
            self.filepath.unlink()

    def _convert_for_json(self, obj: Any) -> Any:
        """Recursively convert non-JSON-serializable values."""
        if isinstance(obj, dict):
            return {k: self._convert_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_for_json(v) for v in obj]
        elif isinstance(obj, tuple):
            return [self._convert_for_json(v) for v in obj]
        elif isinstance(obj, Decimal):
            return float(obj)
        elif isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, date):
            return obj.isoformat()
        elif isinstance(obj, Enum):
            return obj.value
        return obj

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
