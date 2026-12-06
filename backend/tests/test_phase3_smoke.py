"""Essential Phase 3 API smoke test covering health, discovery, contacts, saves, and matching."""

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
async def test_phase3_core_apis():
    db = InMemoryDatabaseManager()
    summary = await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)
    assert summary.contacts_processed == 451
    assert summary.companies_processed == 448
    assert summary.opportunities_processed == 469

    settings = Settings(
        mongodb_uri="mongodb://inmemory-test",
        jwt_secret_key="phase3-smoke-secret",
    )
    app = create_app(settings=settings, db=db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        assert (await client.get("/api/health")).status_code == 200

        # 2. Register & confirm profile
        reg = await client.post(
            "/api/auth/register",
            json={"email": "dev@example.com", "password": "StrongPassword123", "full_name": "Dev Kumar"},
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        prof = await client.put(
            "/api/profile",
            headers=headers,
            json={
                "full_name": "Dev Kumar",
                "email": "dev@example.com",
                "skills": ["Python", "FastAPI", "React", "Machine Learning", "LLMs"],
                "preferred_roles": ["AI Engineer Intern"],
                "preferred_locations": ["Remote", "Bengaluru"],
                "work_experience": [{"company": "Acme", "job_title": "Backend Intern", "duration": "3m", "highlights": ["Python APIs"]}],
                "projects": [{"name": "NLP Bot", "description": "Built LLM tool", "technologies": ["Python"]}],
                "interests": ["AI Startups"],
                "graduation_year": 2026,
            },
        )
        assert prof.status_code == 200

        # 3. Companies directory & detail
        comps = await client.get("/api/companies?q=Bryckel")
        assert comps.status_code == 200
        assert comps.json()["total"] == 1
        company_id = comps.json()["items"][0]["id"]

        detail = await client.get(f"/api/companies/{company_id}")
        assert detail.status_code == 200
        assert len(detail.json()["contacts"]) >= 1
        assert len(detail.json()["opportunities"]) >= 1

        # 4. Hiring contacts directory & bookmarking
        contacts = await client.get("/api/contacts?contact_type=HR&limit=5")
        assert contacts.status_code == 200
        assert contacts.json()["total"] == 62
        contact_id = contacts.json()["items"][0]["id"]

        save_ct = await client.post(f"/api/contacts/{contact_id}/save", headers=headers)
        assert save_ct.status_code == 200
        saved_ct_list = await client.get("/api/contacts/saved", headers=headers)
        assert saved_ct_list.status_code == 200
        assert saved_ct_list.json()["total"] == 1

        # 5. Opportunities discovery & bookmarking
        opps = await client.get("/api/opportunities?batch=2026&limit=5")
        assert opps.status_code == 200
        opp_id = opps.json()["items"][0]["id"]
        assert (await client.post(f"/api/opportunities/{opp_id}/save", headers=headers)).status_code == 200

        # 6. Weighted Matching Engine & persistence
        matches = await client.get("/api/matches?limit=5", headers=headers)
        assert matches.status_code == 200
        m_data = matches.json()
        assert m_data["total"] == 469
        assert m_data["items"][0]["overall_score"] > 50.0
        assert len(db.candidate_matches.docs) > 0
