"""Database connection and session management for FinUp.

Supports both SQLite (local development) and PostgreSQL (production).
"""

import os
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from packages.database.models import Base


def get_database_url() -> str:
    """
    Get database URL from environment or use SQLite default.

    Environment variables:
    - DATABASE_URL: Full database URL (for production PostgreSQL)
    - FINUP_DB_PATH: Path to SQLite file (for local development)

    Priority:
    1. DATABASE_URL (if set, use PostgreSQL)
    2. FINUP_DB_PATH (if set, use custom SQLite path)
    3. Default to local SQLite file

    Returns:
        Database connection URL
    """
    # Check for production PostgreSQL URL first
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        # Handle Vercel Postgres / Neon URL format
        # They use postgres:// but SQLAlchemy needs postgresql://
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        return database_url

    # Use SQLite for local development
    db_path = os.getenv("FINUP_DB_PATH", "finup.db")
    return f"sqlite:///{db_path}"


# Create engine with appropriate settings
database_url = get_database_url()

# Configure engine based on database type
if database_url.startswith("sqlite"):
    # SQLite-specific settings
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},  # Required for SQLite with FastAPI
        echo=os.getenv("FINUP_DB_ECHO", "").lower() == "true",
    )
else:
    # PostgreSQL settings
    engine = create_engine(
        database_url,
        pool_pre_ping=True,  # Verify connections before use
        pool_size=5,
        max_overflow=10,
        echo=os.getenv("FINUP_DB_ECHO", "").lower() == "true",
    )

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """
    Initialize database tables.

    Creates all tables defined in models if they don't exist.
    Call this at application startup.
    """
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Get database session with automatic cleanup.

    Usage:
        with get_db() as db:
            db.query(Model).all()

    Or as FastAPI dependency:
        def endpoint(db: Session = Depends(get_db)):
            ...

    Yields:
        SQLAlchemy Session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_session() -> Session:
    """
    Get a new database session (caller responsible for closing).

    Use get_db() generator when possible for automatic cleanup.

    Returns:
        SQLAlchemy Session
    """
    return SessionLocal()
