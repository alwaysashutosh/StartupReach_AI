"""End-to-end tests for Admin RBAC, overview metrics, user role management, and curation."""

from __future__ import annotations

from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.routers import admin as admin_router
from app.services.csv_ingestion import ingest_csv_to_db
from tests.test_csv_ingestion import InMemoryDatabaseManager


CSV_PATH = Path(__file__).resolve().parents[2] / "Openings_Sheet.csv"


@pytest.mark.asyncio
async def test_admin_flow_end_to_end(monkeypatch):
    db = InMemoryDatabaseManager()
    await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)

    settings = Settings(
        mongodb_uri="mongodb://inmemory-test",
        jwt_secret_key="admin-test-secret-key-at-least-32-bytes-long",
        admin_emails="boss@example.com",
        csv_source_path=str(CSV_PATH),
    )
    app = create_app(settings=settings, db=db)

    async def fake_check_mx(domain: str) -> list[str]:
        return ["aspmx.l.google.com"] if domain else []

    monkeypatch.setattr(admin_router, "check_domain_mx", fake_check_mx)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Candidate user cannot access admin endpoints
        cand_reg = await client.post(
            "/api/auth/register",
            json={"email": "cand@example.com", "password": "StrongPassword123", "full_name": "Candidate One"},
        )
        assert cand_reg.status_code == 201
        assert cand_reg.json()["user"]["role"] == "candidate"
        cand_headers = {"Authorization": f"Bearer {cand_reg.json()['access_token']}"}
        cand_id = cand_reg.json()["user"]["id"]

        assert (await client.get("/api/admin/overview", headers=cand_headers)).status_code == 403
        assert (await client.get("/api/admin/users", headers=cand_headers)).status_code == 403

        # 2. Admin user registered via admin_emails gets admin role
        adm_reg = await client.post(
            "/api/auth/register",
            json={"email": "boss@example.com", "password": "StrongPassword123", "full_name": "Admin Boss"},
        )
        assert adm_reg.status_code == 201
        assert adm_reg.json()["user"]["role"] == "admin"
        adm_headers = {"Authorization": f"Bearer {adm_reg.json()['access_token']}"}
        adm_id = adm_reg.json()["user"]["id"]

        # 3. Overview & users list (no password_hash or resume leaks)
        ov = await client.get("/api/admin/overview", headers=adm_headers)
        assert ov.status_code == 200
        assert ov.json()["total_companies"] == 448
        assert ov.json()["total_contacts"] == 451
        assert ov.json()["admin_users"] == 1

        users_res = await client.get("/api/admin/users", headers=adm_headers)
        assert users_res.status_code == 200
        assert users_res.json()["total"] == 2
        assert all("password_hash" not in u for u in users_res.json()["items"])

        # 4. Self-demotion blocked; promoting candidate succeeds
        self_demote = await client.patch(
            f"/api/admin/users/{adm_id}/role",
            headers=adm_headers,
            json={"role": "candidate"},
        )
        assert self_demote.status_code == 400

        promote = await client.patch(
            f"/api/admin/users/{cand_id}/role",
            headers=adm_headers,
            json={"role": "admin"},
        )
        assert promote.status_code == 200
        assert promote.json()["role"] == "admin"

        # 5. Curate company metadata & verify propagation
        comp_list = (await client.get("/api/admin/companies?q=Bryckel", headers=adm_headers)).json()
        comp_id = comp_list["items"][0]["id"]
        curated = await client.patch(
            f"/api/admin/companies/{comp_id}",
            headers=adm_headers,
            json={
                "company_name": "Bryckel AI",
                "website": "https://bryckel.ai",
                "industry": "Real Estate AI",
                "description": "AI lease intelligence platform.",
            },
        )
        assert curated.status_code == 200
        assert curated.json()["website"] == "https://bryckel.ai"

        # 6. Curate contact & run passive domain MX check
        ct_list = (await client.get("/api/admin/contacts?q=bryckel", headers=adm_headers)).json()
        ct_id = ct_list["items"][0]["id"]
        mx_res = await client.post(f"/api/admin/contacts/{ct_id}/check-domain", headers=adm_headers)
        assert mx_res.status_code == 200
        assert mx_res.json()["has_mx_record"] is True
        assert mx_res.json()["verification_status"] == "Domain checked"

        # 7. Trigger CSV dry-run from admin endpoint
        ing_res = await client.post("/api/admin/ingest-csv?dry_run=true", headers=adm_headers)
        assert ing_res.status_code == 200
        assert ing_res.json()["opportunities_processed"] == 469
