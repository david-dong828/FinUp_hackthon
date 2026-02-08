from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from apps.api.dependencies import get_db, get_tracer
from apps.api.schemas.requests import ReviewRequest
from apps.api.schemas.responses import ErrorResponse
from packages.database.repository import FeedbackRepository, RunRepository

router = APIRouter(prefix="/review", tags=["review"])


@router.post(
    "/{run_id}",
    responses={
        404: {"model": ErrorResponse},
    },
)
async def submit_review(
    run_id: str,
    request: ReviewRequest,
    db: Session = Depends(get_db),
):
    """
    Submit a human review/feedback for a run.

    Labels:
    - good: Response was helpful and accurate
    - needs_edit: Response needs improvement
    - unsafe: Response contains problematic content
    """
    run_repo = RunRepository(db)
    feedback_repo = FeedbackRepository(db)

    run = run_repo.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    # Convert label to rating (for backwards compatibility)
    label_to_rating = {
        "good": 5,
        "needs_edit": 3,
        "unsafe": 1,
    }
    rating = label_to_rating.get(request.label, 3)

    # Save feedback to database
    feedback_repo.save_feedback(
        run_id=run_id,
        rating=rating,
        feedback_text=f"[{request.label}] {request.reason}" if request.reason else f"[{request.label}]",
    )

    return {
        "success": True,
        "run_id": run_id,
        "label": request.label,
        "message": f"Review label '{request.label}' recorded for run {run_id}",
    }


@router.get("/{run_id}")
async def get_review(run_id: str, db: Session = Depends(get_db)):
    """Get the review/feedback status for a run."""
    run_repo = RunRepository(db)
    feedback_repo = FeedbackRepository(db)

    run = run_repo.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    feedbacks = feedback_repo.get_feedback_for_run(run_id)

    return {
        "run_id": run_id,
        "has_review": len(feedbacks) > 0,
        "reviews": feedbacks,
    }
