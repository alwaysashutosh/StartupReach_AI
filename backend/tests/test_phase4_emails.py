"""Essential Phase 4 checks: grounded email generation, quality warnings, and JWT-scoped drafts."""

from __future__ import annotations

from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.services.csv_ingestion import ingest_csv_to_db
from tests.test_csv_ingestion import InMemoryDatabaseManager


CSV_PATH = Path(__file__).resolve().parents[2] / "Openings_Sheet.csv"


@pytest.mark.asyncio
async def test_phase4_email_generation_and_draft_isolation():
    db = InMemoryDatabaseManager()
    await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)

    settings = Settings(
        mongodb_uri="mongodb://inmemory-test",
        jwt_secret_key="phase4-smoke-secret",
    )
    app = create_app(settings=settings, db=db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Auth required
        assert (await client.get("/api/emails/drafts")).status_code == 401

        # 2. Register User A and confirm profile
        reg_a = await client.post(
            "/api/auth/register",
            json={"email": "ananya@example.com", "password": "StrongPassword123", "full_name": "Ananya Rao"},
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        await client.put(
            "/api/profile",
            headers=headers_a,
            json={
                "full_name": "Ananya Rao",
                "email": "ananya@example.com",
                "college_university": "IIIT Hyderabad",
                "degree": "B.Tech CSE",
                "graduation_year": 2026,
                "skills": ["Python", "FastAPI", "React", "Machine Learning", "LLMs"],
                "work_experience": [
                    {
                        "company": "FinLab",
                        "job_title": "Backend Intern",
                        "duration": "May 2025 - Jul 2025",
                        "highlights": ["Built async REST services with FastAPI and MongoDB"],
                    }
                ],
                "projects": [
                    {
                        "name": "DocQuery",
                        "description": "Document search assistant",
                        "technologies": ["Python", "FastAPI", "React"],
                    }
                ],
                "interests": ["AI Startups", "Backend Engineering"],
                "preferred_roles": ["AI Engineer Intern"],
                "preferred_locations": ["Remote"],
            },
        )

        # 3. Pick an opportunity and contact
        opp_res = await client.get("/api/opportunities?q=Bryckel&limit=1")
        opp = opp_res.json()["items"][0]
        comp_detail = (await client.get(f"/api/companies/{opp['company_id']}")).json()
        contact = comp_detail["contacts"][0]

        # 4. Generate personalized email
        gen_res = await client.post(
            "/api/emails/generate",
            headers=headers_a,
            json={"opportunity_id": opp["id"], "contact_id": contact["id"], "variant": 0},
        )
        assert gen_res.status_code == 200
        gen = gen_res.json()
        assert gen["company_name"] == "Bryckel.ai"
        assert gen["recipient_email"] == contact["normalized_email"]
        assert 60 <= gen["word_count"] <= 200
        assert "Ananya Rao" in gen["body"]
        assert "FinLab" in gen["body"]
        assert "match" not in gen["subject"].lower()  # Never expose match score
        assert "%" not in gen["body"]
        assert any("deliverability" in w.lower() for w in gen["warnings"])

        # 5. Save draft
        create_res = await client.post(
            "/api/emails/drafts",
            headers=headers_a,
            json={
                "company_id": opp["company_id"],
                "opportunity_id": opp["id"],
                "contact_id": contact["id"],
                "recipient_email": gen["recipient_email"],
                "subject": gen["subject"],
                "body": gen["body"],
                "generation_method": gen["generation_method"],
                "status": "Draft",
            },
        )
        assert create_res.status_code == 201
        draft_id = create_res.json()["id"]

        # 6. Edit draft -> auto transitions Draft -> Edited
        edit_res = await client.put(
            f"/api/emails/drafts/{draft_id}",
            headers=headers_a,
            json={"subject": gen["subject"] + " (Edited)"},
        )
        assert edit_res.status_code == 200
        assert edit_res.json()["status"] == "Edited"

        # 7. User B cannot read/modify/delete User A's draft
        reg_b = await client.post(
            "/api/auth/register",
            json={"email": "other@example.com", "password": "StrongPassword123", "full_name": "Other User"},
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
        assert (await client.get(f"/api/emails/drafts/{draft_id}", headers=headers_b)).status_code == 404
        assert (await client.delete(f"/api/emails/drafts/{draft_id}", headers=headers_b)).status_code == 404

        # 8. Invalid email rejected
        bad_email = await client.post(
            "/api/emails/drafts",
            headers=headers_a,
            json={
                "company_id": opp["company_id"],
                "opportunity_id": opp["id"],
                "recipient_email": "not-an-email",
                "subject": "Test",
                "body": "Test body",
            },
        )
        assert bad_email.status_code == 422
