"""Protected user profile and PDF resume upload endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.models.entities import (
    CandidateProfilePublic,
    CandidateProfileUpsert,
    ResumeUploadResponse,
)
from app.services.resume_parser import (
    ResumeValidationError,
    parse_resume_text,
    save_private_resume,
    validate_and_extract_pdf,
)


router = APIRouter(prefix="/api/profile", tags=["profile"])


def _build_public_profile(doc: dict[str, Any] | None, current_user: dict[str, Any]) -> CandidateProfilePublic:
    if not doc:
        return CandidateProfilePublic(
            user_id=current_user["id"],
            full_name=current_user["full_name"],
            email=current_user["email"],
            has_resume=False,
            profile_completed=False,
        )

    extracted_text = doc.get("extracted_text") or ""
    preview = (extracted_text[:500] + "...") if len(extracted_text) > 500 else (extracted_text or None)
    return CandidateProfilePublic(
        user_id=current_user["id"],
        full_name=doc.get("full_name") or current_user["full_name"],
        email=doc.get("email") or current_user["email"],
        education=doc.get("education", []),
        college_university=doc.get("college_university", ""),
        degree=doc.get("degree", ""),
        graduation_year=doc.get("graduation_year"),
        skills=doc.get("skills", []),
        work_experience=doc.get("work_experience", []),
        companies=doc.get("companies", []),
        job_titles=doc.get("job_titles", []),
        projects=doc.get("projects", []),
        technologies=doc.get("technologies", []),
        interests=doc.get("interests", []),
        preferred_roles=doc.get("preferred_roles", []),
        preferred_locations=doc.get("preferred_locations", []),
        career_goals=doc.get("career_goals", ""),
        has_resume=bool(doc.get("resume_storage_path") or extracted_text),
        resume_filename=doc.get("resume_filename"),
        resume_uploaded_at=doc.get("resume_uploaded_at"),
        extracted_text_preview=preview,
        profile_completed=bool(doc.get("profile_completed", False)),
        updated_at=doc.get("updated_at"),
    )


@router.get("", response_model=CandidateProfilePublic)
async def get_my_profile(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> CandidateProfilePublic:
    db = request.app.state.db
    doc = await db.candidate_profiles.find_one({"user_id": current_user["id"]})
    return _build_public_profile(doc, current_user)


@router.put("", response_model=CandidateProfilePublic)
async def upsert_my_profile(
    payload: CandidateProfileUpsert,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> CandidateProfilePublic:
    db = request.app.state.db
    now = datetime.now(timezone.utc)

    update_fields = payload.model_dump()
    update_fields["email"] = str(payload.email).lower().strip()
    update_fields["full_name"] = payload.full_name.strip()
    update_fields["user_id"] = current_user["id"]
    update_fields["profile_completed"] = True
    update_fields["updated_at"] = now

    await db.candidate_profiles.update_one(
        {"user_id": current_user["id"]},
        {
            "$set": update_fields,
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )

    saved = await db.candidate_profiles.find_one({"user_id": current_user["id"]})
    return _build_public_profile(saved, current_user)


@router.post("/resume", response_model=ResumeUploadResponse)
async def upload_and_parse_resume(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    default_settings: Settings = Depends(get_settings),
) -> ResumeUploadResponse:
    settings: Settings = getattr(request.app.state, "settings", None) or default_settings
    file_bytes = await file.read()
    filename = file.filename or "resume.pdf"

    try:
        pdf_result = validate_and_extract_pdf(
            file_bytes=file_bytes,
            filename=filename,
            content_type=file.content_type,
            max_bytes=settings.resume_max_bytes,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    storage_path = save_private_resume(
        storage_dir=settings.resume_storage_dir,
        user_id=current_user["id"],
        file_bytes=file_bytes,
        gcs_bucket_name=settings.gcs_bucket_name,
    )
    extracted = parse_resume_text(
        pdf_result.text,
        fallback_name=current_user.get("full_name", ""),
    )

    now = datetime.now(timezone.utc)
    db = request.app.state.db
    await db.candidate_profiles.update_one(
        {"user_id": current_user["id"]},
        {
            "$set": {
                "user_id": current_user["id"],
                "resume_filename": filename,
                "resume_storage_path": storage_path,
                "resume_uploaded_at": now,
                "extracted_text": pdf_result.text,
                "updated_at": now,
            },
            "$setOnInsert": {
                "full_name": extracted.full_name or current_user["full_name"],
                "email": current_user["email"],
                "profile_completed": False,
                "created_at": now,
            },
        },
        upsert=True,
    )

    preview = (pdf_result.text[:500] + "...") if len(pdf_result.text) > 500 else pdf_result.text
    return ResumeUploadResponse(
        filename=filename,
        page_count=pdf_result.page_count,
        char_count=len(pdf_result.text),
        extracted=extracted,
        extracted_text_preview=preview,
    )
