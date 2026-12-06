"""JWT-protected Intelligent Matching endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.security import get_current_user
from app.models.entities import MatchListResponse, OpportunityMatchItem
from app.services.matching_engine import (
    profile_completeness_warnings,
    score_opportunity,
)


router = APIRouter(prefix="/api/matches", tags=["matches"])


def _require_db(request: Request):
    db = request.app.state.db
    if not db.is_connected():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected.",
        )
    return db


@router.get("", response_model=MatchListResponse)
async def get_ranked_matches(
    request: Request,
    q: str | None = Query(default=None, description="Filter by role, company, or skills"),
    location: str | None = Query(default=None),
    batch: int | None = Query(default=None, ge=2015, le=2035),
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    min_comp: int | None = Query(default=None, ge=0),
    comp_unit: str | None = Query(default=None),
    has_contacts: bool | None = Query(default=None),
    saved_only: bool = Query(default=False),
    persist: bool = Query(default=True, description="Save computed matches for this user in MongoDB"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> MatchListResponse:
    db = _require_db(request)
    profile = await db.candidate_profiles.find_one({"user_id": current_user["id"]})
    if not profile:
        profile = {
            "user_id": current_user["id"],
            "full_name": current_user.get("full_name", ""),
            "email": current_user.get("email", ""),
            "profile_completed": False,
        }

    warnings = profile_completeness_warnings(profile)

    saved_docs = await db.saved_opportunities.find({"user_id": current_user["id"]}).to_list(length=500)
    saved_ids = {s["opportunity_id"] for s in saved_docs}

    opps = await db.opportunities.find({}).to_list(length=1000)
    now = datetime.now(timezone.utc)

    scored_items: list[OpportunityMatchItem] = []
    for opp in opps:
        opp_copy = dict(opp)
        opp_copy["is_saved"] = opp_copy["id"] in saved_ids
        match_item = score_opportunity(profile, opp_copy)
        scored_items.append(match_item)

    if persist and scored_items:
        # Persist top 100 matches for the authenticated user in MongoDB
        top_to_save = sorted(scored_items, key=lambda m: m.overall_score, reverse=True)[:100]
        for m in top_to_save:
            await db.candidate_matches.update_one(
                {"user_id": current_user["id"], "opportunity_id": m.opportunity_id},
                {
                    "$set": {
                        "user_id": current_user["id"],
                        "opportunity_id": m.opportunity_id,
                        "company_id": m.company_id,
                        "overall_score": m.overall_score,
                        "factor_scores": m.factor_scores.model_dump(),
                        "matching_skills": m.matching_skills,
                        "missing_skills": m.missing_skills,
                        "role_relevance_explanation": m.role_relevance_explanation,
                        "location_compatibility": m.location_compatibility,
                        "recommendation_reason": m.recommendation_reason,
                        "computed_at": now,
                    },
                    "$setOnInsert": {"id": str(uuid.uuid4())},
                },
                upsert=True,
            )

    # Apply requested filters after scoring
    filtered: list[OpportunityMatchItem] = []
    q_lower = q.strip().lower() if q and q.strip() else ""
    loc_lower = location.strip().lower() if location and location.strip() else ""

    for item in scored_items:
        if item.overall_score < min_score:
            continue
        if saved_only and not item.is_saved:
            continue
        if batch is not None and batch not in item.eligible_batches:
            continue
        if has_contacts is True and item.contact_count <= 0:
            continue
        if has_contacts is False and item.contact_count > 0:
            continue
        if loc_lower and not any(loc_lower in l.lower() for l in item.locations) and loc_lower not in item.location.lower():
            continue
        if q_lower:
            haystack = f"{item.company_name} {item.role} {' '.join(item.matching_skills)} {item.notes}".lower()
            if q_lower not in haystack:
                continue
        if min_comp is not None or comp_unit:
            # Match against raw opportunity compensation parsed metadata
            raw_opp = next((o for o in opps if o["id"] == item.opportunity_id), None)
            cp = (raw_opp or {}).get("compensation_parsed") or {}
            if comp_unit and cp.get("unit") != comp_unit:
                continue
            if min_comp is not None and (cp.get("max_amount") or 0) < min_comp:
                continue
        filtered.append(item)

    filtered.sort(key=lambda m: (m.overall_score, m.contact_count), reverse=True)
    total = len(filtered)
    page = filtered[offset : offset + limit]

    return MatchListResponse(
        items=page,
        total=total,
        limit=limit,
        offset=offset,
        profile_completed=bool(profile.get("profile_completed", False)),
        profile_warnings=warnings,
    )
