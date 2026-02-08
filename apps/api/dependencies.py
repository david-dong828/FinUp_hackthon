import os
from functools import lru_cache
from typing import Generator

from sqlalchemy.orm import Session

from packages.database.database import SessionLocal, get_db as db_generator, init_db
from packages.database.repository import FeedbackRepository, RunRepository
from packages.llm.factory import LLMProviderFactory
from packages.llm.provider import LLMConfig, LLMProvider
from packages.observability.tracer import OpikTracer


def get_db() -> Generator[Session, None, None]:
    """Get database session as FastAPI dependency."""
    yield from db_generator()


def get_run_repository(db: Session) -> RunRepository:
    """Get run repository instance."""
    return RunRepository(db)


def get_feedback_repository(db: Session) -> FeedbackRepository:
    """Get feedback repository instance."""
    return FeedbackRepository(db)


@lru_cache()
def get_llm_config() -> LLMConfig:
    """Get LLM configuration from environment."""
    return LLMConfig(
        model=os.getenv("FINUP_LLM_MODEL", "gpt-4o-mini"),
        temperature=0.7,
        max_tokens=2000,
    )


@lru_cache()
def get_llm_provider() -> LLMProvider:
    """Get LLM provider instance."""
    return LLMProviderFactory.from_env()


@lru_cache()
def get_tracer() -> OpikTracer:
    """Get Opik tracer instance."""
    return OpikTracer(
        project_name=os.getenv("OPIK_PROJECT_NAME", "finup-web"),
        enabled=os.getenv("OPIK_ENABLED", "true").lower() == "true",
    )


def get_version_tag() -> str:
    """Get current version tag."""
    return os.getenv("FINUP_VERSION", "web-v1")


def get_allowed_origins() -> list[str]:
    """Get allowed CORS origins."""
    origins = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    )
    return [origin.strip() for origin in origins.split(",")]
