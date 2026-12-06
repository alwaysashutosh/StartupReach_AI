"""Company Directory, Opportunity Discovery, and Saved Opportunities endpoints."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.security import get_current_user, get_optional_current_user
from app.models.entities import (
    CompanyDetailResponse,
    CompanyDoc,
    CompanyListResponse,
    ContactDoc,
    OpportunityDirectoryItem,
    OpportunityDoc,
    OpportunityListResponse,
)


router = APIRouter(prefix="/api", tags=["discovery"])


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


@router.get("/companies", response_model=CompanyListResponse)
async def list_companies(
    request: Request,
    q: str | None = Query(default=None, description="Search by company name, role, or location"),
    location: str | None = Query(default=None),
    work_mode: str | None = Query(default=None),
    has_contacts: bool | None = Query(default=None),
    include_anonymous: bool = Query(default=True),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> CompanyListResponse:
    db = _require_db(request)
    query: dict[str, Any] = {}

    if not include_anonymous:
        query["is_anonymous"] = False
    if location and location.strip():
        query["locations"] = {"$regex": re.escape(location.strip()), "$options": "i"}
    if work_mode and work_mode.strip():
        query["work_modes"] = work_mode.strip().lower()
    if has_contacts is True:
        query["contact_count"] = {"$gt": 0}
    elif has_contacts is False:
        query["contact_count"] = 0
    if q and q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"company_name": {"$regex": escaped, "$options": "i"}},
            {"locations": {"$regex": escaped, "$options": "i"}},
            {"roles_preview": {"$regex": escaped, "$options": "i"}},
            {"email_domains": {"$regex": escaped, "$options": "i"}},
        ]

    total = await db.companies.count_documents(query)
    cursor = (
        db.companies.find(query)
        .sort([("opportunity_count", -1), ("company_name", 1)])
        .skip(offset)
        .limit(limit)
    )
    docs = await cursor.to_list(length=limit)
    items = [CompanyDoc(**_strip_mongo_id(d)) for d in docs]
    return CompanyListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/companies/{company_id}", response_model=CompanyDetailResponse)
async def get_company_detail(company_id: str, request: Request) -> CompanyDetailResponse:
    db = _require_db(request)
    company_doc = await db.companies.find_one({"id": company_id})
    if not company_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    opp_docs = await (
        db.opportunities.find({"company_id": company_id})
        .sort("source_row_number", 1)
        .to_list(length=100)
    )
    contact_docs = await (
        db.contacts.find({"company_id": company_id})
        .sort("normalized_email", 1)
        .to_list(length=50)
    )

    return CompanyDetailResponse(
        company=CompanyDoc(**_strip_mongo_id(company_doc)),
        opportunities=[OpportunityDoc(**_strip_mongo_id(o)) for o in opp_docs],
        contacts=[ContactDoc(**_strip_mongo_id(c)) for c in contact_docs],
    )


@router.get("/opportunities/saved", response_model=OpportunityListResponse)
async def list_saved_opportunities(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> OpportunityListResponse:
    db = _require_db(request)
    saved_docs = await db.saved_opportunities.find({"user_id": current_user["id"]}).to_list(length=500)
    saved_ids = [s["opportunity_id"] for s in saved_docs]
    if not saved_ids:
        return OpportunityListResponse(items=[], total=0, limit=limit, offset=offset)

    query = {"id": {"$in": saved_ids}}
    total = await db.opportunities.count_documents(query)
    docs = await (
        db.opportunities.find(query)
        .sort("source_row_number", 1)
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )
    items = [OpportunityDirectoryItem(**_strip_mongo_id(d), is_saved=True) for d in docs]
    return OpportunityListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/opportunities", response_model=OpportunityListResponse)
async def list_opportunities(
    request: Request,
    q: str | None = Query(default=None, description="Search by company, role, or notes"),
    location: str | None = Query(default=None),
    batch: int | None = Query(default=None, ge=2015, le=2035),
    work_mode: str | None = Query(default=None),
    min_comp: int | None = Query(default=None, ge=0),
    comp_unit: str | None = Query(default=None),
    has_contacts: bool | None = Query(default=None),
    saved_only: bool = Query(default=False),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] | None = Depends(get_optional_current_user),
) -> OpportunityListResponse:
    db = _require_db(request)

    saved_ids: set[str] = set()
    if current_user is not None:
        saved_docs = await db.saved_opportunities.find({"user_id": current_user["id"]}).to_list(length=500)
        saved_ids = {s["opportunity_id"] for s in saved_docs}
    elif saved_only:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to view saved opportunities.",
        )

    query: dict[str, Any] = {}
    if saved_only:
        query["id"] = {"$in": list(saved_ids)}
    if batch is not None:
        query["eligible_batches"] = batch
    if location and location.strip():
        query["locations"] = {"$regex": re.escape(location.strip()), "$options": "i"}
    if work_mode and work_mode.strip():
        query["work_mode"] = work_mode.strip().lower()
    if comp_unit and comp_unit.strip():
        query["compensation_parsed.unit"] = comp_unit.strip()
    if min_comp is not None:
        query["compensation_parsed.max_amount"] = {"$gte": min_comp}
    if has_contacts is True:
        query["contact_count"] = {"$gt": 0}
    elif has_contacts is False:
        query["contact_count"] = 0
    if q and q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"role": {"$regex": escaped, "$options": "i"}},
            {"company_name": {"$regex": escaped, "$options": "i"}},
            {"notes": {"$regex": escaped, "$options": "i"}},
        ]

    total = await db.opportunities.count_documents(query)
    docs = await (
        db.opportunities.find(query)
        .sort("source_row_number", 1)
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )
    items = [
        OpportunityDirectoryItem(**_strip_mongo_id(d), is_saved=(d["id"] in saved_ids))
        for d in docs
    ]
    return OpportunityListResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/opportunities/{opportunity_id}/save")
async def save_opportunity(
    opportunity_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    opp = await db.opportunities.find_one({"id": opportunity_id})
    if not opp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found.")

    now = datetime.now(timezone.utc)
    await db.saved_opportunities.update_one(
        {"user_id": current_user["id"], "opportunity_id": opportunity_id},
        {
            "$set": {
                "user_id": current_user["id"],
                "opportunity_id": opportunity_id,
                "company_id": opp["company_id"],
            },
            "$setOnInsert": {"id": str(uuid.uuid4()), "created_at": now},
        },
        upsert=True,
    )
    return {"saved": True, "opportunity_id": opportunity_id}


@router.delete("/opportunities/{opportunity_id}/save")
async def unsave_opportunity(
    opportunity_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    await db.saved_opportunities.delete_one(
        {"user_id": current_user["id"], "opportunity_id": opportunity_id}
    )
    return {"saved": False, "opportunity_id": opportunity_id}
