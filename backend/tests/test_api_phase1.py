"""API endpoint tests for Phase 1 (Health, JWT Auth, Companies & Opportunities)."""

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
async def test_health_auth_and_company_endpoints():
    db = InMemoryDatabaseManager()
    await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)

    settings = Settings(
        mongodb_uri="mongodb://inmemory-test",
        jwt_secret_key="test-secret-key-for-phase-1-only",
    )
    app = create_app(settings=settings, db=db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        health_res = await client.get("/api/health")
        assert health_res.status_code == 200
        assert health_res.json()["database_connected"] is True

        # 2. Register
        reg_res = await client.post(
            "/api/auth/register",
            json={
                "email": "Candidate@Example.com",
                "password": "StrongPassword123",
                "full_name": "Aarav Sharma",
            },
        )
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        assert reg_res.json()["user"]["email"] == "candidate@example.com"

        # 3. Duplicate registration rejected
        dup_res = await client.post(
            "/api/auth/register",
            json={
                "email": "candidate@example.com",
                "password": "StrongPassword123",
                "full_name": "Aarav Sharma",
            },
        )
        assert dup_res.status_code == 409

        # 4. Login & /me
        login_res = await client.post(
            "/api/auth/login",
            json={"email": "candidate@example.com", "password": "StrongPassword123"},
        )
        assert login_res.status_code == 200
        me_res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_res.status_code == 200
        assert me_res.json()["full_name"] == "Aarav Sharma"

        # 5. Companies list & detail
        list_res = await client.get("/api/companies?q=Bryckel")
        assert list_res.status_code == 200
        data = list_res.json()
        assert data["total"] == 1
        company_id = data["items"][0]["id"]

        detail_res = await client.get(f"/api/companies/{company_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["company"]["display_name"] == "Bryckel.ai"
        assert len(detail["opportunities"]) >= 1
        assert detail["founders"] == []

        # 6. Opportunities endpoint
        opp_res = await client.get("/api/opportunities?batch=2026&limit=5")
        assert opp_res.status_code == 200
        assert opp_res.json()["total"] > 0
