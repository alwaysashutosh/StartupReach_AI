"""Phase 5 checks: self-only test sending safety guard, SMTP mock, and Outreach Tracker APIs."""

from __future__ import annotations

from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.services import email_sender
from app.services.csv_ingestion import ingest_csv_to_db
from tests.test_csv_ingestion import InMemoryDatabaseManager


CSV_PATH = Path(__file__).resolve().parents[2] / "Openings_Sheet.csv"


@pytest.mark.asyncio
async def test_phase5_self_only_send_and_outreach_tracker(monkeypatch):
    db = InMemoryDatabaseManager()
    await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)

    settings = Settings(
        mongodb_uri="mongodb://inmemory-test",
        jwt_secret_key="phase5-test-secret-key-at-least-32-bytes",
        smtp_username="sender@example.com",
        smtp_password="app-password-placeholder",
    )
    app = create_app(settings=settings, db=db)

    captured_smtp: list[dict] = []

    def fake_send_smtp_sync(**kwargs):
        captured_smtp.append(kwargs)

    monkeypatch.setattr(email_sender, "_send_smtp_sync", fake_send_smtp_sync)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/api/outreach")).status_code == 401

        reg_a = await client.post(
            "/api/auth/register",
            json={"email": "me@example.com", "password": "StrongPassword123", "full_name": "Me Candidate"},
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        opp = (await client.get("/api/opportunities?q=Bryckel&limit=1")).json()["items"][0]
        comp_detail = (await client.get(f"/api/companies/{opp['company_id']}")).json()
        contact = comp_detail["contacts"][0]

        draft = (
            await client.post(
                "/api/emails/drafts",
                headers=headers_a,
                json={
                    "company_id": opp["company_id"],
                    "opportunity_id": opp["id"],
                    "contact_id": contact["id"],
                    "recipient_email": contact["normalized_email"],
                    "subject": "Interest in AI Engineer Intern",
                    "body": "Hello team, sharing my Python and FastAPI experience.",
                },
            )
        ).json()

        # 1. Safety lock rejects sending to external contact or another email
        blocked = await client.post(
            f"/api/emails/drafts/{draft['id']}/send-test",
            headers=headers_a,
            json={"target_email": contact["normalized_email"]},
        )
        assert blocked.status_code == 403
        assert len(captured_smtp) == 0

        # 2. Valid test send delivers strictly to authenticated user's own email
        sent = await client.post(
            f"/api/emails/drafts/{draft['id']}/send-test",
            headers=headers_a,
            json={"follow_up_date": "2026-12-12", "notes": "Check reply in 5 days"},
        )
        assert sent.status_code == 200
        sent_data = sent.json()
        assert sent_data["delivery_mode"] == "smtp_sent"
        assert sent_data["outreach"]["delivered_to_email"] == "me@example.com"
        assert sent_data["outreach"]["intended_contact_email"] == contact["normalized_email"]
        assert sent_data["outreach"]["status"] == "Follow-up Scheduled"
        assert len(captured_smtp) == 1
        assert captured_smtp[0]["to_email"] == "me@example.com"

        outreach_id = sent_data["outreach"]["id"]

        # 3. Tracker listing & update
        listed = await client.get("/api/outreach", headers=headers_a)
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert listed.json()["status_counts"]["Follow-up Scheduled"] == 1

        patched = await client.patch(
            f"/api/outreach/{outreach_id}",
            headers=headers_a,
            json={"status": "Replied", "notes": "Got interview invite"},
        )
        assert patched.status_code == 200
        assert patched.json()["status"] == "Replied"

        # 4. Cross-user isolation
        reg_b = await client.post(
            "/api/auth/register",
            json={"email": "other2@example.com", "password": "StrongPassword123", "full_name": "Other Two"},
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
        assert (
            await client.patch(
                f"/api/outreach/{outreach_id}",
                headers=headers_b,
                json={"status": "Archived"},
            )
        ).status_code == 404
