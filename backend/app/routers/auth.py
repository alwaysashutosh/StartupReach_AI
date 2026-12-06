"""JWT authentication routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.entities import TokenResponse, UserCreate, UserLogin, UserPublic


router = APIRouter(prefix="/api/auth", tags=["auth"])


def _require_db(request: Request):
    db = request.app.state.db
    if not db.is_connected():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected. Configure MONGODB_URI to enable persistence.",
        )
    return db


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate,
    request: Request,
    default_settings: Settings = Depends(get_settings),
) -> TokenResponse:
    db = _require_db(request)
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings
    normalized_email = payload.email.lower().strip()

    existing = await db.users.find_one({"email": normalized_email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    user_id = str(uuid.uuid4())
    role = "admin" if normalized_email in settings.admin_email_list else "candidate"
    user_doc = {
        "id": user_id,
        "email": normalized_email,
        "full_name": payload.full_name.strip(),
        "role": role,
        "password_hash": hash_password(payload.password),
        "created_at": now,
    }
    await db.users.insert_one(user_doc)

    token = create_access_token(subject=user_id, email=normalized_email, settings=settings)
    return TokenResponse(
        access_token=token,
        user=UserPublic(
            id=user_id,
            email=normalized_email,
            full_name=user_doc["full_name"],
            role=role,
            created_at=now,
        ),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: UserLogin,
    request: Request,
    default_settings: Settings = Depends(get_settings),
) -> TokenResponse:
    db = _require_db(request)
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings
    normalized_email = payload.email.lower().strip()

    user = await db.users.find_one({"email": normalized_email})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    role = user.get("role", "candidate")
    if normalized_email in settings.admin_email_list and role != "admin":
        role = "admin"
        await db.users.update_one({"id": user["id"]}, {"$set": {"role": "admin"}})

    token = create_access_token(subject=user["id"], email=user["email"], settings=settings)
    return TokenResponse(
        access_token=token,
        user=UserPublic(
            id=user["id"],
            email=user["email"],
            full_name=user["full_name"],
            role=role,
            created_at=user["created_at"],
        ),
    )


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserPublic:
    return UserPublic(
        id=current_user["id"],
        email=current_user["email"],
        full_name=current_user["full_name"],
        role=current_user.get("role", "candidate"),
        created_at=current_user["created_at"],
    )
