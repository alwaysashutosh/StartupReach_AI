"""JWT-protected cold email generation and draft management APIs (sending disabled in Phase 4)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.models.entities import (
    DraftStatus,
    EmailDraftCreate,
    EmailDraftDoc,
    EmailDraftListResponse,
    EmailDraftUpdate,
    EmailGenerateRequest,
    GeneratedEmailResponse,
    OutreachRecordDoc,
    TestEmailSendRequest,
    TestEmailSendResponse,
)
from app.services.csv_cleaning import EMAIL_REGEX
from app.services.email_generator import count_words, generate_personalized_email
from app.services.email_sender import SelfRecipientGuardError, send_test_email_to_self


router = APIRouter(prefix="/api/emails", tags=["emails"])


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


def _build_warnings(contact: dict[str, Any] | None) -> list[str]:
    if contact is None:
        return [
            "Contact verification status is Unverified. Verify the recipient address independently before any future outreach."
        ]
    v_status = contact.get("verification_status") or "Unverified"
    if v_status == "Unverified":
        return [
            "Contact verification status is Unverified. Verify the recipient address independently before any future outreach."
        ]
    if v_status == "Syntax valid":
        return [
            "Recipient email is Syntax valid only; this does not confirm mailbox deliverability."
        ]
    return []


@router.post("/generate", response_model=GeneratedEmailResponse)
async def generate_email_draft(
    payload: EmailGenerateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    default_settings: Settings = Depends(get_settings),
) -> GeneratedEmailResponse:
    db = _require_db(request)
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings

    opp = await db.opportunities.find_one({"id": payload.opportunity_id})
    if not opp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found.")

    company = await db.companies.find_one({"id": opp["company_id"]})
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    contact: dict[str, Any] | None = None
    if payload.contact_id:
        contact = await db.contacts.find_one({"id": payload.contact_id})
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")
        if contact["company_id"] != company["id"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected contact does not belong to the opportunity's company.",
            )

    recipient_email = (
        str(payload.recipient_email).lower().strip()
        if payload.recipient_email
        else (contact or {}).get("normalized_email", "")
    )
    if not recipient_email:
        first_contact = await db.contacts.find_one({"company_id": company["id"]})
        if first_contact:
            contact = first_contact
            recipient_email = first_contact["normalized_email"]

    if not recipient_email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No hiring contact email exists for this company. Provide a valid recipient email to generate a draft.",
        )

    profile = await db.candidate_profiles.find_one({"user_id": current_user["id"]})

    try:
        return await generate_personalized_email(
            user=current_user,
            profile=profile,
            company=company,
            opportunity=opp,
            contact=contact,
            recipient_email=recipient_email,
            variant=payload.variant,
            custom_focus=payload.custom_focus,
            settings=settings,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/drafts", response_model=EmailDraftListResponse)
async def list_my_drafts(
    request: Request,
    status_filter: DraftStatus | None = Query(default=None, alias="status"),
    opportunity_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EmailDraftListResponse:
    db = _require_db(request)
    query: dict[str, Any] = {"user_id": current_user["id"]}
    if status_filter:
        query["status"] = status_filter
    if opportunity_id:
        query["opportunity_id"] = opportunity_id

    total = await db.email_drafts.count_documents(query)
    docs = await (
        db.email_drafts.find(query)
        .sort("updated_at", -1)
        .limit(limit)
        .to_list(length=limit)
    )
    return EmailDraftListResponse(
        items=[EmailDraftDoc(**_strip_mongo_id(d)) for d in docs],
        total=total,
    )


@router.post("/drafts", response_model=EmailDraftDoc, status_code=status.HTTP_201_CREATED)
async def create_draft(
    payload: EmailDraftCreate,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EmailDraftDoc:
    db = _require_db(request)

    normalized_recipient = str(payload.recipient_email).lower().strip()
    if not EMAIL_REGEX.match(normalized_recipient):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid recipient email syntax.",
        )

    opp = await db.opportunities.find_one({"id": payload.opportunity_id})
    if not opp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found.")

    company = await db.companies.find_one({"id": payload.company_id})
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found.")

    contact: dict[str, Any] | None = None
    if payload.contact_id:
        contact = await db.contacts.find_one({"id": payload.contact_id})
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    now = datetime.now(timezone.utc)
    draft_doc = EmailDraftDoc(
        id=str(uuid.uuid4()),
        user_id=current_user["id"],
        company_id=company["id"],
        opportunity_id=opp["id"],
        contact_id=(contact or {}).get("id"),
        company_name=company.get("company_name") or opp.get("company_name") or "",
        role=opp.get("role") or opp.get("role_title") or "",
        contact_type=(contact or {}).get("contact_type") or "Unknown",
        contact_verification_status=(contact or {}).get("verification_status") or "Unverified",
        recipient_email=normalized_recipient,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        word_count=count_words(payload.body),
        generation_method=payload.generation_method,
        status=payload.status,
        warnings=_build_warnings(contact),
        created_at=now,
        updated_at=now,
    )
    await db.email_drafts.insert_one(draft_doc.model_dump())
    return draft_doc


@router.get("/drafts/{draft_id}", response_model=EmailDraftDoc)
async def get_draft(
    draft_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EmailDraftDoc:
    db = _require_db(request)
    doc = await db.email_drafts.find_one({"id": draft_id, "user_id": current_user["id"]})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")
    return EmailDraftDoc(**_strip_mongo_id(doc))


@router.put("/drafts/{draft_id}", response_model=EmailDraftDoc)
async def update_draft(
    draft_id: str,
    payload: EmailDraftUpdate,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EmailDraftDoc:
    db = _require_db(request)
    existing = await db.email_drafts.find_one({"id": draft_id, "user_id": current_user["id"]})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")

    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    content_changed = False

    if payload.recipient_email is not None:
        normalized_recipient = str(payload.recipient_email).lower().strip()
        if not EMAIL_REGEX.match(normalized_recipient):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid recipient email syntax.",
            )
        updates["recipient_email"] = normalized_recipient

    if payload.contact_id is not None:
        contact = await db.contacts.find_one({"id": payload.contact_id})
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")
        updates["contact_id"] = contact["id"]
        updates["contact_type"] = contact.get("contact_type") or "Unknown"
        updates["contact_verification_status"] = contact.get("verification_status") or "Unverified"
        updates["warnings"] = _build_warnings(contact)

    if payload.subject is not None:
        clean_subj = payload.subject.strip()
        if clean_subj != existing.get("subject"):
            content_changed = True
        updates["subject"] = clean_subj

    if payload.body is not None:
        clean_body = payload.body.strip()
        if clean_body != existing.get("body"):
            content_changed = True
        updates["body"] = clean_body
        updates["word_count"] = count_words(clean_body)

    if payload.status is not None:
        updates["status"] = payload.status
    elif content_changed and existing.get("status") == "Draft":
        updates["status"] = "Edited"

    await db.email_drafts.update_one(
        {"id": draft_id, "user_id": current_user["id"]},
        {"$set": updates},
    )
    updated = await db.email_drafts.find_one({"id": draft_id, "user_id": current_user["id"]})
    return EmailDraftDoc(**_strip_mongo_id(updated))


@router.delete("/drafts/{draft_id}")
async def delete_draft(
    draft_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    db = _require_db(request)
    existing = await db.email_drafts.find_one({"id": draft_id, "user_id": current_user["id"]})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")
    await db.email_drafts.delete_one({"id": draft_id, "user_id": current_user["id"]})
    return {"deleted": True, "id": draft_id}


@router.post("/drafts/{draft_id}/send-test", response_model=TestEmailSendResponse)
async def send_draft_test_to_self(
    draft_id: str,
    request: Request,
    payload: TestEmailSendRequest | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
    default_settings: Settings = Depends(get_settings),
) -> TestEmailSendResponse:
    """Send a test email strictly to current_user's own email and log it in Outreach Tracker."""
    db = _require_db(request)
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings

    draft = await db.email_drafts.find_one({"id": draft_id, "user_id": current_user["id"]})
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")

    req = payload or TestEmailSendRequest()
    try:
        outcome = await send_test_email_to_self(
            authenticated_user_email=current_user["email"],
            requested_target_email=str(req.target_email) if req.target_email else None,
            intended_company=draft.get("company_name") or "",
            intended_role=draft.get("role") or "",
            intended_contact_email=draft.get("recipient_email") or "",
            subject=draft["subject"],
            body=draft["body"],
            settings=settings,
        )
    except SelfRecipientGuardError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SMTP delivery failed: {exc}",
        ) from exc

    now = datetime.now(timezone.utc)
    follow_up_date = req.follow_up_date.strip() if req.follow_up_date else None
    outreach_status = "Follow-up Scheduled" if follow_up_date else "Test Sent"

    record = OutreachRecordDoc(
        id=str(uuid.uuid4()),
        user_id=current_user["id"],
        draft_id=draft["id"],
        company_id=draft["company_id"],
        opportunity_id=draft["opportunity_id"],
        contact_id=draft.get("contact_id"),
        company_name=draft.get("company_name") or "",
        role=draft.get("role") or "",
        intended_contact_email=draft.get("recipient_email") or "",
        contact_type=draft.get("contact_type") or "Unknown",
        delivered_to_email=outcome.delivered_to_email,
        subject=draft["subject"],
        body=draft["body"],
        delivery_mode=outcome.delivery_mode,
        smtp_configured=outcome.smtp_configured,
        status=outreach_status,
        sent_at=now,
        follow_up_date=follow_up_date,
        notes=req.notes.strip(),
        updated_at=now,
    )
    await db.outreach_emails.insert_one(record.model_dump())

    return TestEmailSendResponse(
        outreach=record,
        delivery_mode=outcome.delivery_mode,
        message=outcome.message,
    )
