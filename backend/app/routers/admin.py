"""Admin-only endpoints for overview metrics, user role management, and dataset curation."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.config import ROOT_DIR, Settings, get_settings
from app.core.security import require_admin
from app.models.entities import (
    AdminCompanyUpdate,
    AdminContactUpdate,
    AdminDomainCheckResponse,
    AdminOverviewResponse,
    AdminUserItem,
    AdminUserListResponse,
    AdminUserRoleUpdate,
    CompanyDoc,
    CompanyListResponse,
    ContactDoc,
    ContactListResponse,
    ContactDirectoryItem,
    IngestionSummary,
)
from app.services.csv_ingestion import ingest_csv_to_db
from app.services.domain_checker import check_domain_mx


router = APIRouter(prefix="/api/admin", tags=["admin"])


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


@router.get("/overview", response_model=AdminOverviewResponse)
async def get_admin_overview(
    request: Request,
    _: dict[str, Any] = Depends(require_admin),
) -> AdminOverviewResponse:
    db = _require_db(request)

    users = await db.users.find({}).to_list(length=5000)
    profiles = await db.candidate_profiles.find({}).to_list(length=5000)
    companies = await db.companies.find({}).to_list(length=5000)
    contacts = await db.contacts.find({}).to_list(length=5000)
    drafts = await db.email_drafts.find({}).to_list(length=5000)

    total_opportunities = await db.opportunities.count_documents({})
    total_saved_opportunities = await db.saved_opportunities.count_documents({})
    total_saved_contacts = await db.saved_contacts.count_documents({})

    contact_types = Counter(c.get("contact_type", "Unknown") for c in contacts)
    contact_verifications = Counter(c.get("verification_status", "Unverified") for c in contacts)
    draft_statuses = Counter(d.get("status", "Draft") for d in drafts)

    return AdminOverviewResponse(
        total_users=len(users),
        admin_users=sum(1 for u in users if u.get("role", "candidate") == "admin"),
        total_profiles=len(profiles),
        completed_profiles=sum(1 for p in profiles if p.get("profile_completed")),
        total_companies=len(companies),
        anonymous_companies=sum(1 for c in companies if c.get("is_anonymous")),
        enriched_companies=sum(
            1 for c in companies if c.get("website") or c.get("description") or c.get("industry")
        ),
        total_opportunities=total_opportunities,
        total_contacts=len(contacts),
        contacts_by_type=dict(contact_types),
        contacts_by_verification=dict(contact_verifications),
        total_saved_opportunities=total_saved_opportunities,
        total_saved_contacts=total_saved_contacts,
        total_email_drafts=len(drafts),
        drafts_by_status=dict(draft_statuses),
    )


@router.get("/users", response_model=AdminUserListResponse)
async def list_users_for_admin(
    request: Request,
    _: dict[str, Any] = Depends(require_admin),
) -> AdminUserListResponse:
    db = _require_db(request)
    users = await db.users.find({}).sort("created_at", -1).to_list(length=1000)
    profiles = await db.candidate_profiles.find({}).to_list(length=1000)
    profile_by_uid = {p["user_id"]: p for p in profiles}

    items: list[AdminUserItem] = []
    for u in users:
        prof = profile_by_uid.get(u["id"], {})
        items.append(
            AdminUserItem(
                id=u["id"],
                email=u["email"],
                full_name=u["full_name"],
                role=u.get("role", "candidate"),
                profile_completed=bool(prof.get("profile_completed", False)),
                has_resume=bool(prof.get("resume_storage_path") or prof.get("extracted_text")),
                created_at=u["created_at"],
            )
        )
    return AdminUserListResponse(items=items, total=len(items))


@router.patch("/users/{user_id}/role", response_model=AdminUserItem)
async def update_user_role(
    user_id: str,
    payload: AdminUserRoleUpdate,
    request: Request,
    current_admin: dict[str, Any] = Depends(require_admin),
) -> AdminUserItem:
    db = _require_db(request)
    target = await db.users.find_one({"id": user_id})
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user_id == current_admin["id"] and payload.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove admin privileges from your own currently active account.",
        )

    await db.users.update_one({"id": user_id}, {"$set": {"role": payload.role}})
    prof = await db.candidate_profiles.find_one({"user_id": user_id}) or {}
    return AdminUserItem(
        id=target["id"],
        email=target["email"],
        full_name=target["full_name"],
        role=payload.role,
        profile_completed=bool(prof.get("profile_completed", False)),
        has_resume=bool(prof.get("resume_storage_path") or prof.get("extracted_text")),
        created_at=target["created_at"],
    )


@router.get("/companies", response_model=CompanyListResponse)
async def list_companies_for_curation(
    request: Request,
    q: str | None = Query(default=None),
    only_anonymous: bool = Query(default=False),
    only_unenriched: bool = Query(default=False),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: dict[str, Any] = Depends(require_admin),
) -> CompanyListResponse:
    db = _require_db(request)
    query: dict[str, Any] = {}
    if only_anonymous:
        query["is_anonymous"] = True
    if only_unenriched:
        query["website"] = None
        query["description"] = None
    if q and q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"company_name": {"$regex": escaped, "$options": "i"}},
            {"location": {"$regex": escaped, "$options": "i"}},
        ]

    total = await db.companies.count_documents(query)
    docs = await (
        db.companies.find(query)
        .sort([("is_anonymous", -1), ("company_name", 1)])
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )
    return CompanyListResponse(
        items=[CompanyDoc(**_strip_mongo_id(d)) for d in docs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/companies/{company_id}", response_model=CompanyDoc)
async def curate_company(
    company_id: str,
    payload: AdminCompanyUpdate,
    request: Request,
    _: dict[str, Any] = Depends(require_admin),
) -> CompanyDoc:
    db = _require_db(request)
    existing = await db.companies.find_one({"id": company_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    now = datetime.now(timezone.utc)
    updates: dict[str, Any] = {"updated_at": now}

    if payload.company_name is not None:
        clean_name = payload.company_name.strip()
        updates["company_name"] = clean_name
        updates["display_name"] = clean_name
        updates["normalized_name"] = re.sub(r"\s+", " ", clean_name.lower()).strip()
        updates["is_anonymous"] = False
    if payload.location is not None:
        clean_loc = payload.location.strip()
        updates["location"] = clean_loc
        updates["locations"] = [l.strip() for l in clean_loc.split(",") if l.strip()]
    if payload.website is not None:
        updates["website"] = payload.website.strip() or None
    if payload.industry is not None:
        updates["industry"] = payload.industry.strip() or None
    if payload.description is not None:
        updates["description"] = payload.description.strip() or None
    if payload.source is not None and payload.source.strip():
        updates["source"] = payload.source.strip()

    await db.companies.update_one({"id": company_id}, {"$set": updates})

    if "company_name" in updates:
        await db.opportunities.update_many(
            {"company_id": company_id},
            {"$set": {"company_name": updates["company_name"], "updated_at": now}},
        )
        await db.contacts.update_many(
            {"company_id": company_id},
            {"$set": {"company_name": updates["company_name"], "updated_at": now}},
        )

    updated = await db.companies.find_one({"id": company_id})
    return CompanyDoc(**_strip_mongo_id(updated))


@router.get("/contacts", response_model=ContactListResponse)
async def list_contacts_for_curation(
    request: Request,
    q: str | None = Query(default=None),
    contact_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: dict[str, Any] = Depends(require_admin),
) -> ContactListResponse:
    db = _require_db(request)
    query: dict[str, Any] = {}
    if contact_type:
        query["contact_type"] = contact_type
    if verification_status:
        query["verification_status"] = verification_status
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
    items = [ContactDirectoryItem(**_strip_mongo_id(d)) for d in docs]
    return ContactListResponse(items=items, total=total, limit=limit, offset=offset)


@router.patch("/contacts/{contact_id}", response_model=ContactDoc)
async def curate_contact(
    contact_id: str,
    payload: AdminContactUpdate,
    request: Request,
    _: dict[str, Any] = Depends(require_admin),
) -> ContactDoc:
    db = _require_db(request)
    existing = await db.contacts.find_one({"id": contact_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if payload.contact_type is not None:
        updates["contact_type"] = payload.contact_type
    if payload.verification_status is not None:
        updates["verification_status"] = payload.verification_status
    if payload.source is not None and payload.source.strip():
        updates["source"] = payload.source.strip()

    await db.contacts.update_one({"id": contact_id}, {"$set": updates})
    updated = await db.contacts.find_one({"id": contact_id})
    return ContactDoc(**_strip_mongo_id(updated))


@router.post("/contacts/{contact_id}/check-domain", response_model=AdminDomainCheckResponse)
async def check_contact_domain(
    contact_id: str,
    request: Request,
    _: dict[str, Any] = Depends(require_admin),
) -> AdminDomainCheckResponse:
    db = _require_db(request)
    existing = await db.contacts.find_one({"id": contact_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    domain = existing.get("domain") or existing["normalized_email"].split("@", 1)[-1]
    mx_hosts = await check_domain_mx(domain)
    has_mx = len(mx_hosts) > 0

    current_status = existing.get("verification_status", "Syntax valid")
    if has_mx:
        new_status = current_status if current_status == "Verified" else "Domain checked"
        note = f"Found {len(mx_hosts)} MX record(s) for {domain}. Does not guarantee individual mailbox deliverability."
    else:
        new_status = "Unverified"
        note = f"No MX records returned for {domain}."

    await db.contacts.update_one(
        {"id": contact_id},
        {"$set": {"verification_status": new_status, "updated_at": datetime.now(timezone.utc)}},
    )

    return AdminDomainCheckResponse(
        contact_id=contact_id,
        domain=domain,
        has_mx_record=has_mx,
        mx_hosts=mx_hosts[:5],
        verification_status=new_status,
        note=note,
    )


@router.post("/ingest-csv", response_model=IngestionSummary)
async def trigger_csv_ingestion(
    request: Request,
    dry_run: bool = Query(default=True),
    _: dict[str, Any] = Depends(require_admin),
    default_settings: Settings = Depends(get_settings),
) -> IngestionSummary:
    db = _require_db(request)
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings
    csv_path = Path(settings.csv_source_path)
    if not csv_path.exists():
        candidate = ROOT_DIR / "Openings_Sheet.csv"
        if candidate.exists():
            csv_path = candidate
    try:
        return await ingest_csv_to_db(csv_path=csv_path, db=db, dry_run=dry_run)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
