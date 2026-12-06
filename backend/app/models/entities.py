"""Domain schemas for Users, Companies, Opportunities, and Founders."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


VerificationStatus = Literal[
    "unverified",
    "domain_inferred",
    "publicly_verified",
]

ContactType = Literal[
    "HR",
    "Recruiter",
    "Careers",
    "General company contact",
    "Unknown",
]

ContactVerificationStatus = Literal[
    "Unverified",
    "Syntax valid",
    "Domain checked",
    "Verified",
]

WorkMode = Literal["remote", "hybrid", "onsite", "unspecified"]
UserRole = Literal["candidate", "admin"]


# ---------------------------------------------------------------------------
# Auth & User Schemas
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: UserRole = "candidate"
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# ---------------------------------------------------------------------------
# Parsed / Normalized Opportunity Value Objects
# ---------------------------------------------------------------------------


class ParsedEmailContact(BaseModel):
    """Email extracted from the CSV Email IDs column with conservative categorization."""

    email: str
    normalized_email: str
    domain: str
    contact_type: ContactType
    verification_status: ContactVerificationStatus = "Syntax valid"
    is_free_provider: bool = False


class ParsedCompensation(BaseModel):
    raw: str = ""
    min_amount: int | None = None
    max_amount: int | None = None
    unit: Literal["monthly_inr", "lpa_inr", "unspecified"] = "unspecified"


# ---------------------------------------------------------------------------
# Separate Core Entities: Company, Opportunity, Contact
# ---------------------------------------------------------------------------


class CompanyDoc(BaseModel):
    id: str
    company_key: str
    company_name: str
    normalized_name: str
    display_name: str
    raw_names: list[str] = Field(default_factory=list)
    is_anonymous: bool = False
    name_origin: Literal["explicit", "inferred_from_email_domain", "anonymous_placeholder"] = "explicit"
    location: str = ""
    locations: list[str] = Field(default_factory=list)
    work_modes: list[WorkMode] = Field(default_factory=list)
    email_domains: list[str] = Field(default_factory=list)
    roles_preview: list[str] = Field(default_factory=list)
    opportunity_count: int = 0
    contact_count: int = 0

    website: str | None = None
    industry: str | None = None
    description: str | None = None
    source: str = "Openings_Sheet.csv"

    created_at: datetime
    updated_at: datetime


class OpportunityDoc(BaseModel):
    """Represents one row from Openings_Sheet.csv, preserving all 7 original columns."""

    id: str
    company_id: str
    company_name: str = ""
    source_row_number: int

    # Original CSV columns preserved verbatim
    raw_company: str
    raw_role: str
    raw_batch_eligible: str
    raw_compensation: str
    raw_email_ids: str
    raw_location: str
    raw_notes: str

    # Canonical Phase 3 fields
    role: str
    role_title: str
    batch_eligible: str
    eligible_batches: list[int] = Field(default_factory=list)
    compensation: str
    compensation_parsed: ParsedCompensation
    location: str
    locations: list[str] = Field(default_factory=list)
    work_mode: WorkMode = "unspecified"
    notes: str = ""
    contact_count: int = 0
    source: str = "Openings_Sheet.csv"

    created_at: datetime
    updated_at: datetime


class ContactDoc(BaseModel):
    """Hiring or general company contact extracted from Openings_Sheet.csv."""

    id: str
    company_id: str
    company_name: str = ""
    email: str
    normalized_email: str
    domain: str = ""
    contact_type: ContactType = "Unknown"
    verification_status: ContactVerificationStatus = "Syntax valid"
    is_free_provider: bool = False
    source: str = "Openings_Sheet.csv"
    source_row_numbers: list[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ContactDirectoryItem(ContactDoc):
    is_saved: bool = False
    associated_roles: list[str] = Field(default_factory=list)


class OpportunityDirectoryItem(OpportunityDoc):
    is_saved: bool = False


class CompanyDetailResponse(BaseModel):
    company: CompanyDoc
    opportunities: list[OpportunityDoc]
    contacts: list[ContactDoc] = Field(default_factory=list)


class CompanyListResponse(BaseModel):
    items: list[CompanyDoc]
    total: int
    limit: int
    offset: int


class OpportunityListResponse(BaseModel):
    items: list[OpportunityDirectoryItem]
    total: int
    limit: int
    offset: int


class ContactListResponse(BaseModel):
    items: list[ContactDirectoryItem]
    total: int
    limit: int
    offset: int


class IngestionSummary(BaseModel):
    csv_path: str
    total_rows_read: int
    companies_processed: int
    opportunities_processed: int
    contacts_processed: int
    duplicate_companies_merged: int = 0
    duplicate_contacts_skipped: int = 0
    invalid_emails_count: int = 0
    invalid_email_samples: list[str] = Field(default_factory=list)
    anonymous_companies: int = 0
    rows_without_email: int = 0
    contact_type_breakdown: dict[str, int] = Field(default_factory=dict)
    dry_run: bool = False


# ---------------------------------------------------------------------------
# Phase 3: Intelligent Matching Schemas
# ---------------------------------------------------------------------------


class FactorScoreBreakdown(BaseModel):
    technical_skills: float = 0.0
    technical_skills_weighted: float = 0.0
    role_relevance: float = 0.0
    role_relevance_weighted: float = 0.0
    experience: float = 0.0
    experience_weighted: float = 0.0
    career_interests: float = 0.0
    career_interests_weighted: float = 0.0
    location_preference: float = 0.0
    location_preference_weighted: float = 0.0


class OpportunityMatchItem(BaseModel):
    opportunity_id: str
    company_id: str
    company_name: str
    role: str
    location: str
    locations: list[str] = Field(default_factory=list)
    work_mode: WorkMode = "unspecified"
    compensation: str
    batch_eligible: str
    eligible_batches: list[int] = Field(default_factory=list)
    notes: str = ""
    contact_count: int = 0
    is_saved: bool = False
    overall_score: float
    factor_scores: FactorScoreBreakdown
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    role_relevance_explanation: str = ""
    location_compatibility: str = ""
    recommendation_reason: str = ""


class MatchListResponse(BaseModel):
    items: list[OpportunityMatchItem]
    total: int
    limit: int
    offset: int
    profile_completed: bool = False
    profile_warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 2: Candidate Profile & Resume Intelligence Schemas
# ---------------------------------------------------------------------------


class EducationItem(BaseModel):
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    graduation_year: int | None = None


class ExperienceItem(BaseModel):
    company: str = ""
    job_title: str = ""
    duration: str = ""
    highlights: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    name: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)


class ExtractedResumeData(BaseModel):
    full_name: str = ""
    education: list[EducationItem] = Field(default_factory=list)
    college_university: str = ""
    degree: str = ""
    graduation_year: int | None = None
    skills: list[str] = Field(default_factory=list)
    work_experience: list[ExperienceItem] = Field(default_factory=list)
    companies: list[str] = Field(default_factory=list)
    job_titles: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)


class CandidateProfileUpsert(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    education: list[EducationItem] = Field(default_factory=list)
    college_university: str = ""
    degree: str = ""
    graduation_year: int | None = Field(default=None, ge=1980, le=2035)
    skills: list[str] = Field(default_factory=list)
    work_experience: list[ExperienceItem] = Field(default_factory=list)
    companies: list[str] = Field(default_factory=list)
    job_titles: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    career_goals: str = ""


class CandidateProfilePublic(CandidateProfileUpsert):
    user_id: str
    has_resume: bool = False
    resume_filename: str | None = None
    resume_uploaded_at: datetime | None = None
    extracted_text_preview: str | None = None
    profile_completed: bool = False
    updated_at: datetime | None = None


class ResumeUploadResponse(BaseModel):
    filename: str
    page_count: int
    char_count: int
    extraction_status: Literal["success"] = "success"
    extracted: ExtractedResumeData
    extracted_text_preview: str


# ---------------------------------------------------------------------------
# Phase 4: Personalized Cold Email Generation & Draft Schemas
# ---------------------------------------------------------------------------


DraftStatus = Literal["Draft", "Edited", "Ready for review"]


class EmailGenerateRequest(BaseModel):
    opportunity_id: str
    contact_id: str | None = None
    recipient_email: EmailStr | None = None
    variant: int = Field(default=0, ge=0, le=20)
    custom_focus: str = Field(default="", max_length=250)


class GeneratedEmailResponse(BaseModel):
    opportunity_id: str
    company_id: str
    contact_id: str | None = None
    company_name: str
    role: str
    recipient_email: str
    contact_type: str = "Unknown"
    contact_verification_status: str = "Unverified"
    subject: str
    body: str
    word_count: int
    generation_method: str
    warnings: list[str] = Field(default_factory=list)


class EmailDraftCreate(BaseModel):
    company_id: str
    opportunity_id: str
    contact_id: str | None = None
    recipient_email: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=6000)
    generation_method: str = "structured_personalization_v1"
    status: DraftStatus = "Draft"


class EmailDraftUpdate(BaseModel):
    contact_id: str | None = None
    recipient_email: EmailStr | None = None
    subject: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=6000)
    status: DraftStatus | None = None


class EmailDraftDoc(BaseModel):
    id: str
    user_id: str
    company_id: str
    opportunity_id: str
    contact_id: str | None = None
    company_name: str = ""
    role: str = ""
    contact_type: str | None = None
    contact_verification_status: str | None = None
    recipient_email: str
    subject: str
    body: str
    word_count: int = 0
    generation_method: str
    status: DraftStatus = "Draft"
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EmailDraftListResponse(BaseModel):
    items: list[EmailDraftDoc]
    total: int


# ---------------------------------------------------------------------------
# Admin Operations & Curation Schemas
# ---------------------------------------------------------------------------


class AdminOverviewResponse(BaseModel):
    total_users: int
    admin_users: int
    total_profiles: int
    completed_profiles: int
    total_companies: int
    anonymous_companies: int
    enriched_companies: int
    total_opportunities: int
    total_contacts: int
    contacts_by_type: dict[str, int] = Field(default_factory=dict)
    contacts_by_verification: dict[str, int] = Field(default_factory=dict)
    total_saved_opportunities: int
    total_saved_contacts: int
    total_email_drafts: int
    drafts_by_status: dict[str, int] = Field(default_factory=dict)


class AdminUserItem(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: UserRole = "candidate"
    profile_completed: bool = False
    has_resume: bool = False
    created_at: datetime


class AdminUserListResponse(BaseModel):
    items: list[AdminUserItem]
    total: int


class AdminUserRoleUpdate(BaseModel):
    role: UserRole


class AdminCompanyUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=180)
    location: str | None = Field(default=None, max_length=200)
    website: str | None = Field(default=None, max_length=300)
    industry: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=1500)
    source: str | None = Field(default=None, max_length=300)


class AdminContactUpdate(BaseModel):
    contact_type: ContactType | None = None
    verification_status: ContactVerificationStatus | None = None
    source: str | None = Field(default=None, max_length=300)


class AdminDomainCheckResponse(BaseModel):
    contact_id: str
    domain: str
    has_mx_record: bool
    mx_hosts: list[str] = Field(default_factory=list)
    verification_status: ContactVerificationStatus
    note: str


# ---------------------------------------------------------------------------
# Phase 5: Controlled Test Email Sending & Outreach Follow-up Tracker
# ---------------------------------------------------------------------------


OutreachStatus = Literal[
    "Test Sent",
    "Follow-up Due",
    "Follow-up Scheduled",
    "Replied",
    "Archived",
]


class TestEmailSendRequest(BaseModel):
    target_email: EmailStr | None = None
    follow_up_date: str | None = Field(default=None, max_length=20)
    notes: str = Field(default="", max_length=1000)


class OutreachRecordDoc(BaseModel):
    id: str
    user_id: str
    draft_id: str
    company_id: str
    opportunity_id: str
    contact_id: str | None = None
    company_name: str = ""
    role: str = ""
    intended_contact_email: str = ""
    contact_type: str = "Unknown"
    delivered_to_email: str
    subject: str
    body: str
    delivery_mode: Literal["smtp_sent", "simulated_no_smtp"]
    smtp_configured: bool = False
    status: OutreachStatus = "Test Sent"
    sent_at: datetime
    follow_up_date: str | None = None
    notes: str = ""
    updated_at: datetime


class TestEmailSendResponse(BaseModel):
    outreach: OutreachRecordDoc
    delivery_mode: Literal["smtp_sent", "simulated_no_smtp"]
    message: str


class OutreachUpdateRequest(BaseModel):
    status: OutreachStatus | None = None
    follow_up_date: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)


class OutreachListResponse(BaseModel):
    items: list[OutreachRecordDoc]
    total: int
    status_counts: dict[str, int] = Field(default_factory=dict)

