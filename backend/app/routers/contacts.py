"""Hiring Contact Directory & user-specific saved contacts endpoints."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.security import get_current_user, get_optional_current_user
from app.models.entities import ContactDirectoryItem, ContactListResponse


router = APIRouter(prefix="/api/contacts", tags=["contacts"])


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


@router.get("/saved", response_model=ContactListResponse)
async def list_saved_contacts(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ContactListResponse:
    db = _require_db(request)
    saved_docs = await db.saved_contacts.find({"user_id": current_user["id"]}).to_list(length=500)
    saved_ids = [s["contact_id"] for s in saved_docs]
    if not saved_ids:
        return ContactListResponse(items=[], total=0, limit=limit, offset=offset)

    query = {"id": {"$in": saved_ids}}
    total = await db.contacts.count_documents(query)
    docs = await (
        db.contacts.find(query)
        .sort([("company_name", 1), ("normalized_email", 1)])
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )

    company_ids = list({d["company_id"] for d in docs})
    opps = await db.opportunities.find({"company_id": {"$in": company_ids}}).to_list(length=500)
    roles_by_company: dict[str, list[str]] = {}
    for o in opps:
        roles_by_company.setdefault(o["company_id"], [])
        role = o.get("role") or o.get("role_title") or ""
        if role and role not in roles_by_company[o["company_id"]]:
            roles_by_company[o["company_id"]].append(role)

    items = [
        ContactDirectoryItem(
            **_strip_mongo_id(d),
            is_saved=True,
            associated_roles=roles_by_company.get(d["company_id"], [])[:5],
        )
        for d in docs
    ]
    return ContactListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("", response_model=ContactListResponse)
async def list_contacts(
    request: Request,
    q: str | None = Query(default=None, description="Search by company name or email address"),
    contact_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    company_id: str | None = Query(default=None),
    saved_only: bool = Query(default=False),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] | None = Depends(get_optional_current_user),
) -> ContactListResponse:
    db = _require_db(request)

    saved_ids: set[str] = set()
    if current_user is not None:
        saved_docs = await db.saved_contacts.find({"user_id": current_user["id"]}).to_list(length=500)
        saved_ids = {s["contact_id"] for s in saved_docs}
    elif saved_only:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to view saved contacts.",
        )

    query: dict[str, Any] = {}
    if company_id:
        query["company_id"] = company_id
    if contact_type:
        query["contact_type"] = contact_type
    if verification_status:
        query["verification_status"] = verification_status
    if saved_only:
        query["id"] = {"$in": list(saved_ids)}
    if q and q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"company_name": {"$regex": escaped, "$options": "i"}},
            {"normalized_email": {"$regex": escaped, "$options": "i"}},
        ]

    total = await db.contacts.count_documents(query)
    docs = await (
        db.contacts.find(query)
        .sort([("company_name", 1), ("normalized_email", 1)])
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )

    company_ids = list({d["company_id"] for d in docs})
    roles_by_company: dict[str, list[str]] = {}
    if company_ids:
        opps = await db.opportunities.find({"company_id": {"$in": company_ids}}).to_list(length=500)
        for o in opps:
            roles_by_company.setdefault(o["company_id"], [])
            role = o.get("role") or o.get("role_title") or ""
            if role and role not in roles_by_company[o["company_id"]]:
                roles_by_company[o["company_id"]].append(role)

    items = [
        ContactDirectoryItem(
            **_strip_mongo_id(d),
            is_saved=(d["id"] in saved_ids),
            associated_roles=roles_by_company.get(d["company_id"], [])[:5],
        )
        for d in docs
    ]
    return ContactListResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/{contact_id}/save")
async def save_contact(
    contact_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    contact = await db.contacts.find_one({"id": contact_id})
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    now = datetime.now(timezone.utc)
    await db.saved_contacts.update_one(
        {"user_id": current_user["id"], "contact_id": contact_id},
        {
            "$set": {
                "user_id": current_user["id"],
                "contact_id": contact_id,
                "company_id": contact["company_id"],
            },
            "$setOnInsert": {"id": str(uuid.uuid4()), "created_at": now},
        },
        upsert=True,
    )
    return {"saved": True, "contact_id": contact_id}


@router.delete("/{contact_id}/save")
async def unsave_contact(
    contact_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    await db.saved_contacts.delete_one(
        {"user_id": current_user["id"], "contact_id": contact_id}
    )
    return {"saved": False, "contact_id": contact_id}
