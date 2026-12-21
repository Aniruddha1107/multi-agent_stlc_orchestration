"""FastAPI application entry point."""

from fastapi import FastAPI

from app.config import settings
from app.logging import logger

app = FastAPI(title=settings.app_name, debug=settings.debug)


@app.get("/health", tags=["health"])
async def health_check() -> dict:
    """API health check endpoint."""
    return {"status": "healthy", "app": settings.app_name, "env": settings.app_env}


@app.get("/", tags=["health"])
async def root() -> dict:
    return {"message": f"Welcome to {settings.app_name}"}
