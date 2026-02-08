"""
FinUp API - Personal Finance Analysis Backend

This FastAPI application provides REST endpoints for the FinUp
personal finance analysis pipeline.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.dependencies import (
    get_allowed_origins,
    get_llm_config,
    get_version_tag,
    init_db,
)
from apps.api.routers import analyze, auth, education, review
from packages.database.database import get_database_url


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup
    print(f"Starting FinUp API v{get_version_tag()}")
    config = get_llm_config()
    print(f"LLM Model: {config.model}")

    # Initialize database
    db_url = get_database_url()
    db_type = "PostgreSQL" if "postgresql" in db_url else "SQLite"
    print(f"Database: {db_type}")
    init_db()
    print("Database initialized")

    yield
    # Shutdown
    print("Shutting down FinUp API")


app = FastAPI(
    title="FinUp API",
    description="Personal Finance Analysis API with AI-powered insights",
    version=get_version_tag(),
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api")
app.include_router(analyze.router, prefix="/api")
app.include_router(education.router, prefix="/api")
app.include_router(review.router, prefix="/api")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "FinUp API",
        "version": get_version_tag(),
        "docs": "/docs",
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    import os
    config = get_llm_config()
    return {
        "status": "ok",
        "version": get_version_tag(),
        "llm_provider": os.getenv("FINUP_LLM_PROVIDER", "openai"),
        "llm_model": config.model,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "apps.api.main:app",
        host="0.0.0.0",
        port=port,
        reload=os.getenv("ENV", "development") == "development",
    )
