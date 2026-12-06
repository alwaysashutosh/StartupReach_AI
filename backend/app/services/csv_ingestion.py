"""Idempotent CSV ingestion service for Openings_Sheet.csv into companies, opportunities, and contacts."""

from __future__ import annotations

import csv
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo import UpdateOne

from app.core.database import DatabaseManager
from app.models.entities import (
    CompanyDoc,
    ContactDoc,
    IngestionSummary,
    OpportunityDoc,
)
from app.services.csv_cleaning import (
    clean_company_name,
    parse_batches,
    parse_compensation,
    parse_emails,
    parse_location,
)


REQUIRED_CSV_COLUMNS = (
    "Company",
    "Role",
    "Batch Eligible",
    "Compensation",
    "Email IDs",
    "Location",
    "Notes",
)
SOURCE_NAME = "Openings_Sheet.csv"


def _deterministic_id(kind: str, key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"startupreach:{kind}:{key}"))


def prepare_ingestion_records(
    csv_path: str | Path,
) -> tuple[list[CompanyDoc], list[OpportunityDoc], list[ContactDoc], IngestionSummary]:
    """Read Openings_Sheet.csv (read-only) and build Company, Opportunity, and Contact documents."""
    path = Path(csv_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"CSV dataset not found at: {path}")

    now = datetime.now(timezone.utc)
    companies_by_key: dict[str, CompanyDoc] = {}
    opportunities: list[OpportunityDoc] = []
    contacts_by_key: dict[tuple[str, str], ContactDoc] = {}

    rows_without_email = 0
    duplicate_companies_merged = 0
    duplicate_contacts_skipped = 0
    invalid_emails: list[str] = []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")

        missing = [col for col in REQUIRED_CSV_COLUMNS if col not in reader.fieldnames]
        if missing:
            raise ValueError(f"CSV is missing required columns: {missing}")

        for idx, row in enumerate(reader, start=1):
            raw_company = row.get("Company") or ""
            raw_role = row.get("Role") or ""
            raw_batch = row.get("Batch Eligible") or ""
            raw_comp = row.get("Compensation") or ""
            raw_emails = row.get("Email IDs") or ""
            raw_location = row.get("Location") or ""
            raw_notes = row.get("Notes") or ""

            parsed_emails, row_invalid = parse_emails(raw_emails)
            invalid_emails.extend(row_invalid)
            if not parsed_emails:
                rows_without_email += 1

            comp_info = clean_company_name(raw_company, parsed_emails, idx)
            company_id = _deterministic_id("company", comp_info.company_key)

            locations, work_mode = parse_location(raw_location)
            batches = parse_batches(raw_batch)
            compensation = parse_compensation(raw_comp)
            role_title = " ".join(raw_role.split()) or "Unspecified Role"

            existing = companies_by_key.get(comp_info.company_key)
            if existing is None:
                companies_by_key[comp_info.company_key] = CompanyDoc(
                    id=company_id,
                    company_key=comp_info.company_key,
                    company_name=comp_info.display_name,
                    normalized_name=comp_info.normalized_name,
                    display_name=comp_info.display_name,
                    raw_names=[raw_company.strip()] if raw_company.strip() else [],
                    is_anonymous=comp_info.is_anonymous,
                    name_origin=comp_info.name_origin,
                    location=", ".join(locations) if locations else raw_location.strip(),
                    locations=list(locations),
                    work_modes=[work_mode] if work_mode != "unspecified" else [],
                    email_domains=sorted({e.domain for e in parsed_emails if not e.is_free_provider}),
                    roles_preview=[role_title],
                    opportunity_count=1,
                    contact_count=0,
                    source=SOURCE_NAME,
                    created_at=now,
                    updated_at=now,
                )
            else:
                duplicate_companies_merged += 1
                if raw_company.strip() and raw_company.strip() not in existing.raw_names:
                    existing.raw_names.append(raw_company.strip())
                for d in (e.domain for e in parsed_emails if not e.is_free_provider):
                    if d not in existing.email_domains:
                        existing.email_domains.append(d)
                for loc in locations:
                    if loc not in existing.locations:
                        existing.locations.append(loc)
                existing.location = ", ".join(existing.locations)
                if work_mode != "unspecified" and work_mode not in existing.work_modes:
                    existing.work_modes.append(work_mode)
                if role_title not in existing.roles_preview and len(existing.roles_preview) < 5:
                    existing.roles_preview.append(role_title)
                existing.opportunity_count += 1

            # Create / deduplicate Contact records associated with this company
            for em in parsed_emails:
                contact_pair = (company_id, em.normalized_email)
                existing_contact = contacts_by_key.get(contact_pair)
                if existing_contact is None:
                    contact_id = _deterministic_id(
                        "contact", f"{company_id}:{em.normalized_email}"
                    )
                    contacts_by_key[contact_pair] = ContactDoc(
                        id=contact_id,
                        company_id=company_id,
                        company_name=comp_info.display_name,
                        email=em.email,
                        normalized_email=em.normalized_email,
                        domain=em.domain,
                        contact_type=em.contact_type,
                        verification_status=em.verification_status,
                        is_free_provider=em.is_free_provider,
                        source=SOURCE_NAME,
                        source_row_numbers=[idx],
                        created_at=now,
                        updated_at=now,
                    )
                    companies_by_key[comp_info.company_key].contact_count += 1
                else:
                    duplicate_contacts_skipped += 1
                    if idx not in existing_contact.source_row_numbers:
                        existing_contact.source_row_numbers.append(idx)

            opportunities.append(
                OpportunityDoc(
                    id=_deterministic_id("opportunity", f"row:{idx}"),
                    company_id=company_id,
                    company_name=comp_info.display_name,
                    source_row_number=idx,
                    raw_company=raw_company,
                    raw_role=raw_role,
                    raw_batch_eligible=raw_batch,
                    raw_compensation=raw_comp,
                    raw_email_ids=raw_emails,
                    raw_location=raw_location,
                    raw_notes=raw_notes,
                    role=role_title,
                    role_title=role_title,
                    batch_eligible=raw_batch.strip(),
                    eligible_batches=batches,
                    compensation=raw_comp.strip(),
                    compensation_parsed=compensation,
                    location=", ".join(locations) if locations else raw_location.strip(),
                    locations=locations,
                    work_mode=work_mode,
                    notes=raw_notes.strip(),
                    contact_count=len(parsed_emails),
                    source=SOURCE_NAME,
                    created_at=now,
                    updated_at=now,
                )
            )

    companies = list(companies_by_key.values())
    contacts = list(contacts_by_key.values())
    type_counts = Counter(c.contact_type for c in contacts)

    summary = IngestionSummary(
        csv_path=str(path),
        total_rows_read=len(opportunities),
        companies_processed=len(companies),
        opportunities_processed=len(opportunities),
        contacts_processed=len(contacts),
        duplicate_companies_merged=duplicate_companies_merged,
        duplicate_contacts_skipped=duplicate_contacts_skipped,
        invalid_emails_count=len(invalid_emails),
        invalid_email_samples=invalid_emails[:10],
        anonymous_companies=sum(1 for c in companies if c.is_anonymous),
        rows_without_email=rows_without_email,
        contact_type_breakdown=dict(type_counts),
        dry_run=True,
    )
    return companies, opportunities, contacts, summary


async def ingest_csv_to_db(
    csv_path: str | Path,
    db: DatabaseManager,
    dry_run: bool = False,
) -> IngestionSummary:
    """Idempotently upsert companies, opportunities, and contacts into MongoDB via PyMongo Async."""
    companies, opportunities, contacts, summary = prepare_ingestion_records(csv_path)
    if dry_run:
        return summary

    if not db.is_connected():
        raise RuntimeError("Database is not connected; cannot commit ingestion.")

    company_ops: list[UpdateOne] = []
    for company in companies:
        payload: dict[str, Any] = company.model_dump()
        created_at = payload.pop("created_at")
        company_ops.append(
            UpdateOne(
                {"company_key": company.company_key},
                {"$set": payload, "$setOnInsert": {"created_at": created_at}},
                upsert=True,
            )
        )
    if company_ops:
        await db.companies.bulk_write(company_ops, ordered=False)

    opp_ops: list[UpdateOne] = []
    for opp in opportunities:
        payload = opp.model_dump()
        created_at = payload.pop("created_at")
        opp_ops.append(
            UpdateOne(
                {"source_row_number": opp.source_row_number},
                {"$set": payload, "$setOnInsert": {"created_at": created_at}},
                upsert=True,
            )
        )
    if opp_ops:
        await db.opportunities.bulk_write(opp_ops, ordered=False)

    contact_ops: list[UpdateOne] = []
    for contact in contacts:
        payload = contact.model_dump()
        created_at = payload.pop("created_at")
        contact_ops.append(
            UpdateOne(
                {
                    "company_id": contact.company_id,
                    "normalized_email": contact.normalized_email,
                },
                {"$set": payload, "$setOnInsert": {"created_at": created_at}},
                upsert=True,
            )
        )
    if contact_ops:
        await db.contacts.bulk_write(contact_ops, ordered=False)

    summary.dry_run = False
    return summary
