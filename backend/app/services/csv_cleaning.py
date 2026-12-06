"""Pure, deterministic cleaning and normalization functions for Openings_Sheet.csv."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.models.entities import (
    ContactType,
    ParsedCompensation,
    ParsedEmailContact,
    WorkMode,
)


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
YEAR_REGEX = re.compile(r"\b(20[1-3]\d)\b")
NUMBER_REGEX = re.compile(r"(\d[\d,]*(?:\.\d+)?)")

FREE_EMAIL_DOMAINS = frozenset(
    {
        "gmail.com",
        "yahoo.com",
        "yahoo.co.in",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "icloud.com",
        "proton.me",
        "protonmail.com",
        "rediffmail.com",
    }
)

HR_EXACT = frozenset({"hr", "hrd", "hrsupport", "hrteam"})
RECRUITER_EXACT = frozenset(
    {"recruit", "recruiter", "recruiting", "recruitment", "talent", "talentacquisition"}
)
CAREERS_EXACT = frozenset(
    {
        "careers",
        "career",
        "jobs",
        "job",
        "hiring",
        "intern",
        "interns",
        "internship",
        "apply",
        "resume",
        "cv",
        "opportunities",
    }
)
GENERAL_EXACT = frozenset(
    {
        "info",
        "contact",
        "hello",
        "team",
        "admin",
        "office",
        "support",
        "connect",
        "work",
        "people",
        "enquiry",
        "inquiry",
        "mail",
        "hi",
        "founder",
        "founders",
        "ceo",
        "cto",
        "consultant",
    }
)

ANONYMOUS_COMPANY_PATTERNS = (
    re.compile(r"^stealth\b", re.IGNORECASE),
    re.compile(r"^not\s+named\b", re.IGNORECASE),
    re.compile(r"^company\s+startup\b", re.IGNORECASE),
    re.compile(r"^us\s+fintech\s+startup\b", re.IGNORECASE),
    re.compile(r"^startup\s*\(not\s+shown\)", re.IGNORECASE),
    re.compile(r"^not\s+(shown|stated|available|disclosed)$", re.IGNORECASE),
)

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "new delhi": "New Delhi",
    "delhi ncr": "Delhi NCR",
    "delhi": "Delhi",
    "ncr": "Delhi NCR",
    "mumbai": "Mumbai",
    "pune": "Pune",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "noida": "Noida",
    "kolkata": "Kolkata",
    "ahmedabad": "Ahmedabad",
    "jaipur": "Jaipur",
    "bhopal": "Bhopal",
    "lucknow": "Lucknow",
    "mohali": "Mohali",
    "chandigarh": "Chandigarh",
    "indore": "Indore",
    "kochi": "Kochi",
    "surat": "Surat",
}


@dataclass(frozen=True)
class CleanedCompanyInfo:
    display_name: str
    normalized_name: str
    company_key: str
    is_anonymous: bool
    name_origin: Literal["explicit", "inferred_from_email_domain", "anonymous_placeholder"]


def classify_contact_type(local_part: str) -> ContactType:
    """Conservatively categorize an email's local part based strictly on explicit evidence."""
    lp = local_part.lower().strip()
    segments = [seg for seg in re.split(r"[._\-+]", lp) if seg]

    if lp in HR_EXACT or (segments and segments[0] in HR_EXACT):
        return "HR"
    if lp in RECRUITER_EXACT or any(seg in RECRUITER_EXACT for seg in segments):
        return "Recruiter"
    if lp in CAREERS_EXACT or (segments and segments[0] in CAREERS_EXACT):
        return "Careers"
    if lp in GENERAL_EXACT:
        return "General company contact"
    return "Unknown"


def parse_emails(raw_email_ids: str) -> tuple[list[ParsedEmailContact], list[str]]:
    """Parse multiple emails from a cell, preserving raw values and flagging invalid tokens."""
    raw = (raw_email_ids or "").strip()
    if not raw:
        return [], []

    tokens = [t.strip().strip("<>()[]\"'") for t in re.split(r"[,;\s]+", raw) if t.strip()]
    seen: set[str] = set()
    parsed: list[ParsedEmailContact] = []
    invalid_tokens: list[str] = []

    for token in tokens:
        normalized = token.lower()
        if not EMAIL_REGEX.match(normalized):
            invalid_tokens.append(token)
            continue
        if normalized in seen:
            continue
        seen.add(normalized)

        local_part, domain = normalized.split("@", 1)
        contact_type = classify_contact_type(local_part)
        parsed.append(
            ParsedEmailContact(
                email=token,
                normalized_email=normalized,
                domain=domain,
                contact_type=contact_type,
                verification_status="Syntax valid",
                is_free_provider=domain in FREE_EMAIL_DOMAINS,
            )
        )

    return parsed, invalid_tokens


def clean_company_name(
    raw_company: str,
    parsed_emails: list[ParsedEmailContact],
    row_number: int,
) -> CleanedCompanyInfo:
    """Normalize company display name and compute a safe deduplication key."""
    raw = re.sub(r"\s+", " ", (raw_company or "").strip())

    name_origin: Literal["explicit", "inferred_from_email_domain", "anonymous_placeholder"] = "explicit"
    display = raw

    if re.search(r"\(from email domain\)", display, re.IGNORECASE):
        display = re.sub(r"\s*\(from email domain\)\s*", "", display, flags=re.IGNORECASE).strip()
        name_origin = "inferred_from_email_domain"

    is_anonymous = not display or any(pat.search(display) for pat in ANONYMOUS_COMPANY_PATTERNS)
    if is_anonymous:
        name_origin = "anonymous_placeholder"
        if not display:
            display = f"Unnamed Company (Row {row_number})"

    normalized_name = re.sub(r"\s+", " ", display.lower()).strip()
    corp_domains = [e.domain for e in parsed_emails if not e.is_free_provider]

    if is_anonymous:
        if corp_domains:
            company_key = f"anon-domain:{corp_domains[0]}"
        else:
            company_key = f"anon-row:{row_number}"
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", display.lower()).strip("-")
        company_key = f"name:{slug}" if slug else f"row:{row_number}"

    return CleanedCompanyInfo(
        display_name=display,
        normalized_name=normalized_name,
        company_key=company_key,
        is_anonymous=is_anonymous,
        name_origin=name_origin,
    )


def parse_batches(raw_batch: str) -> list[int]:
    """Extract sorted eligible graduation years from raw Batch Eligible string."""
    years = {int(y) for y in YEAR_REGEX.findall(raw_batch or "")}
    return sorted(years)


def parse_location(raw_location: str) -> tuple[list[str], WorkMode]:
    """Extract normalized locations and infer work mode."""
    raw = re.sub(r"\s+", " ", (raw_location or "").strip())
    if not raw or raw.lower() in {"not stated", "not shown", "n/a", "na"}:
        return [], "unspecified"

    lower = raw.lower()
    has_remote = "remote" in lower or "wfh" in lower or "work from home" in lower
    has_hybrid = "hybrid" in lower
    has_onsite = "on-site" in lower or "onsite" in lower or "in-office" in lower

    if has_hybrid or (has_remote and has_onsite):
        work_mode: WorkMode = "hybrid"
    elif has_remote:
        cleaned_check = re.sub(r"\b(remote|india|wfh|on-site|onsite|hybrid)\b", "", lower)
        cleaned_check = re.sub(r"[/,()\-&\s]+", "", cleaned_check)
        work_mode = "hybrid" if cleaned_check else "remote"
    elif has_onsite:
        work_mode = "onsite"
    else:
        work_mode = "unspecified"

    cleaned = re.sub(r"\((?:on-site|onsite|remote|hybrid|india)\)", "", raw, flags=re.IGNORECASE)
    parts = [p.strip() for p in re.split(r"[/,|&]+", cleaned) if p.strip()]

    locations: list[str] = []
    seen: set[str] = set()
    for part in parts:
        part_lower = part.lower().strip()
        if part_lower in {"remote", "hybrid", "on-site", "onsite", "india"}:
            if part_lower == "remote" and "Remote" not in seen:
                locations.append("Remote")
                seen.add("Remote")
            continue

        matched_alias = None
        for alias, canonical in CITY_ALIASES.items():
            if part_lower == alias or re.search(rf"\b{re.escape(alias)}\b", part_lower):
                matched_alias = canonical
                break

        normalized = matched_alias or part
        if normalized and normalized not in seen:
            locations.append(normalized)
            seen.add(normalized)

    if has_remote and "Remote" not in seen:
        locations.append("Remote")

    if work_mode == "unspecified" and any(loc != "Remote" for loc in locations):
        work_mode = "onsite"

    return locations, work_mode


def parse_compensation(raw_comp: str) -> ParsedCompensation:
    """Parse INR monthly or LPA compensation strings best-effort while preserving raw value."""
    raw = (raw_comp or "").strip()
    if not raw or raw.lower() in {"not stated", "not shown", "na", "n/a", "unpaid"}:
        return ParsedCompensation(raw=raw, unit="unspecified")

    lower = raw.lower()
    if "lpa" in lower or "per annum" in lower or "/ year" in lower:
        unit: Literal["monthly_inr", "lpa_inr", "unspecified"] = "lpa_inr"
    elif "month" in lower or "/ mo" in lower or "stipend" in lower or "₹" in raw:
        unit = "monthly_inr"
    else:
        unit = "unspecified"

    nums: list[int] = []
    for match in NUMBER_REGEX.findall(raw):
        cleaned_num = match.replace(",", "")
        try:
            val = float(cleaned_num)
            if unit == "lpa_inr" and val < 1000:
                nums.append(int(round(val * 100_000)))
            else:
                nums.append(int(round(val)))
        except ValueError:
            continue

    min_amt = nums[0] if nums else None
    max_amt = nums[1] if len(nums) > 1 else min_amt

    return ParsedCompensation(
        raw=raw,
        min_amount=min_amt,
        max_amount=max_amt,
        unit=unit,
    )
