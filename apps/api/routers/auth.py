"""Authentication router for FinUp API."""

from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from apps.api.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    authenticate_user,
    create_access_token,
    create_user,
    get_current_user,
    get_current_user_required,
    get_user_by_email,
)
from apps.api.dependencies import get_db
from apps.api.schemas.responses import ErrorResponse
from packages.database.models import User
from packages.database.repository import RunRepository

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    responses={
        400: {"model": ErrorResponse},
    },
)
async def register(
    user_create: UserCreate,
    db: Session = Depends(get_db),
):
    """
    Register a new user account.

    Returns an access token on successful registration.
    """
    # Check if user already exists
    existing_user = get_user_by_email(db, user_create.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Validate password
    if len(user_create.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters",
        )

    # Create user
    user = create_user(db, user_create)

    # Generate token
    access_token = create_access_token(
        data={"sub": user.user_id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return TokenResponse(
        access_token=access_token,
        user=UserResponse(
            user_id=user.user_id,
            email=user.email,
            name=user.name,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
        ),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse},
    },
)
async def login(
    user_login: UserLogin,
    db: Session = Depends(get_db),
):
    """
    Login with email and password.

    Returns an access token on successful login.
    """
    user = authenticate_user(db, user_login.email, user_login.password)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Generate token
    access_token = create_access_token(
        data={"sub": user.user_id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return TokenResponse(
        access_token=access_token,
        user=UserResponse(
            user_id=user.user_id,
            email=user.email,
            name=user.name,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
        ),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    responses={
        401: {"model": ErrorResponse},
    },
)
async def get_me(
    current_user: User = Depends(get_current_user_required),
):
    """
    Get current user profile.

    Requires authentication.
    """
    return UserResponse(
        user_id=current_user.user_id,
        email=current_user.email,
        name=current_user.name,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        created_at=current_user.created_at,
    )


@router.get("/runs")
async def get_user_runs(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
    limit: int = 10,
    offset: int = 0,
):
    """
    Get analysis runs for the current user.

    Returns a list of past analyses with pagination.
    """
    repository = RunRepository(db)
    runs = repository.get_runs_by_user(current_user.user_id, limit=limit, offset=offset)
    total = repository.count_runs_by_user(current_user.user_id)

    return {
        "runs": [run for run in runs],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
