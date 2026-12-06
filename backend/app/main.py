"""FastAPI application entry point for StartupReach AI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import ROOT_DIR, Settings, get_settings
from app.core.database import DatabaseManager
from app.routers import admin, auth, companies, contacts, emails, health, matches, outreach, profile


def _resolve_frontend_dist() -> Path | None:
    candidates = [
        Path("/app/frontend_dist"),
        Path(__file__).resolve().parents[1] / "frontend_dist",
        ROOT_DIR / "frontend" / "dist",
    ]
    for path in candidates:
        if (path / "index.html").is_file():
            return path
    return None


def create_app(
    settings: Settings | None = None,
    db: DatabaseManager | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    database = db or DatabaseManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = app_settings
        app.state.db = database
        if not database.is_connected() and app_settings.mongodb_uri:
            await database.connect(app_settings)
        yield
        await database.disconnect()

    app = FastAPI(
        title=app_settings.app_name,
        version="0.1.0",
        description="StartupReach AI — Startup discovery and personalized cold-outreach platform.",
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.db = database

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(profile.router)
    app.include_router(companies.router)
    app.include_router(contacts.router)
    app.include_router(matches.router)
    app.include_router(emails.router)
    app.include_router(outreach.router)
    app.include_router(admin.router)

    frontend_dist = _resolve_frontend_dist()
    if frontend_dist is not None:
        assets_dir = frontend_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        index_file = frontend_dist / "index.html"

        @app.get("/", include_in_schema=False)
        async def serve_spa_root():
            return FileResponse(str(index_file))

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa_fallback(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (frontend_dist / full_path).resolve()
            if candidate.is_file() and frontend_dist.resolve() in candidate.parents:
                return FileResponse(str(candidate))
            return FileResponse(str(index_file))

    return app


app = create_app()
