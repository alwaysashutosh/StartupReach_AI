"""Health check endpoints."""

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings


router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(request: Request, settings: Settings = Depends(get_settings)) -> dict:
    db = request.app.state.db
    db_connected = await db.ping() if db.is_connected() else False
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database_configured": bool(settings.mongodb_uri),
        "database_connected": db_connected,
    }
