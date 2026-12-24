"""FastAPI application entry point."""

from fastapi import FastAPI

from app.api.review import router as review_router
from app.api.routes import router as agents_router
from app.api.copilot import router as copilot_router
from app.config import settings
from app.logging import logger
from app.orchestration.routes import router as orchestration_router

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.include_router(agents_router, prefix="/api")
app.include_router(review_router, prefix="/api")
app.include_router(orchestration_router, prefix="/api")
app.include_router(copilot_router)


@app.get("/health", tags=["health"])
async def health_check() -> dict:
    """API health check endpoint."""
    return {"status": "healthy", "app": settings.app_name, "env": settings.app_env}


@app.get("/", tags=["health"])
async def root() -> dict:
    return {"message": f"Welcome to {settings.app_name}"}
