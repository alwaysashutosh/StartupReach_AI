"""JWT-protected Outreach & Follow-up Tracker endpoints."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.security import get_current_user
from app.models.entities import (
    OutreachListResponse,
    OutreachRecordDoc,
    OutreachStatus,
    OutreachUpdateRequest,
)


router = APIRouter(prefix="/api/outreach", tags=["outreach"])


def _require_db(request: Request):
    db = request.app.state.db
    if not db.is_connected():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected.",
        )
    return db


def _strip_mongo_id(doc: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(doc)
    cleaned.pop("_id", None)
    return cleaned


@router.get("", response_model=OutreachListResponse)
async def list_my_outreach(
    request: Request,
    status_filter: OutreachStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, description="Search by company, role, or intended email"),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> OutreachListResponse:
    db = _require_db(request)

    all_user_docs = await (
        db.outreach_emails.find({"user_id": current_user["id"]})
        .sort("updated_at", -1)
        .to_list(length=500)
    )
    status_counts = dict(Counter(d.get("status", "Test Sent") for d in all_user_docs))

    query: dict[str, Any] = {"user_id": current_user["id"]}
    if status_filter:
        query["status"] = status_filter
    if q and q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"company_name": {"$regex": escaped, "$options": "i"}},
            {"role": {"$regex": escaped, "$options": "i"}},
            {"intended_contact_email": {"$regex": escaped, "$options": "i"}},
        ]

    total = await db.outreach_emails.count_documents(query)
    docs = await (
        db.outreach_emails.find(query)
        .sort("updated_at", -1)
        .limit(limit)
        .to_list(length=limit)
    )
    return OutreachListResponse(
        items=[OutreachRecordDoc(**_strip_mongo_id(d)) for d in docs],
        total=total,
        status_counts=status_counts,
    )


@router.patch("/{outreach_id}", response_model=OutreachRecordDoc)
async def update_outreach_record(
    outreach_id: str,
    payload: OutreachUpdateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> OutreachRecordDoc:
    db = _require_db(request)
    existing = await db.outreach_emails.find_one(
        {"id": outreach_id, "user_id": current_user["id"]}
    )
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outreach record not found.",
        )

    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if payload.status is not None:
        updates["status"] = payload.status
    if payload.follow_up_date is not None:
        clean_date = payload.follow_up_date.strip()
        updates["follow_up_date"] = clean_date or None
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip()

    await db.outreach_emails.update_one(
        {"id": outreach_id, "user_id": current_user["id"]},
        {"$set": updates},
    )
    updated = await db.outreach_emails.find_one(
        {"id": outreach_id, "user_id": current_user["id"]}
    )
    return OutreachRecordDoc(**_strip_mongo_id(updated))


@router.delete("/{outreach_id}")
async def delete_outreach_record(
    outreach_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    existing = await db.outreach_emails.find_one(
        {"id": outreach_id, "user_id": current_user["id"]}
    )
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outreach record not found.",
        )
    await db.outreach_emails.delete_one(
        {"id": outreach_id, "user_id": current_user["id"]}
    )
    return {"deleted": True, "id": outreach_id}
