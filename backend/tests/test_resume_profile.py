"""Essential Phase 2 checks: PDF validation, PyMuPDF extraction, and protected profile API."""

from __future__ import annotations

import tempfile
from pathlib import Path

import fitz
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from tests.test_csv_ingestion import InMemoryDatabaseManager


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 16
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.mark.asyncio
async def test_resume_upload_extraction_and_profile_save():
    db = InMemoryDatabaseManager()
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            mongodb_uri="mongodb://inmemory-test",
            jwt_secret_key="phase2-test-secret",
            resume_storage_dir=tmpdir,
        )
        app = create_app(settings=settings, db=db)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Protected endpoint rejects unauthenticated call
            unauth = await client.get("/api/profile")
            assert unauth.status_code == 401

            # 2. Register user
            reg = await client.post(
                "/api/auth/register",
                json={
                    "email": "priya@example.com",
                    "password": "StrongPassword123",
                    "full_name": "Priya Nair",
                },
            )
            assert reg.status_code == 201
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # 3. Reject non-PDF file
            bad_ext = await client.post(
                "/api/profile/resume",
                headers=headers,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert bad_ext.status_code == 422

            # 4. Reject empty/unreadable PDF
            empty_pdf = _make_pdf_bytes([])
            bad_pdf = await client.post(
                "/api/profile/resume",
                headers=headers,
                files={"file": ("blank.pdf", empty_pdf, "application/pdf")},
            )
            assert bad_pdf.status_code == 422

            # 5. Upload realistic text-based resume PDF
            resume_bytes = _make_pdf_bytes(
                [
                    "Priya Nair",
                    "priya@example.com | Bengaluru",
                    "EDUCATION",
                    "NIT Surathkal - B.Tech in Computer Science (2026)",
                    "TECHNICAL SKILLS",
                    "Python, FastAPI, React, MongoDB, Docker, PyMuPDF, Machine Learning",
                    "EXPERIENCE",
                    "AI Engineering Intern | Bryckel.ai | May 2025 - Jul 2025",
                    "- Built semantic document pipelines with Python and FastAPI.",
                    "PROJECTS",
                    "StartupReach Engine | Built an NLP search tool with React and MongoDB",
                    "INTERESTS",
                    "AI Startups, Backend Systems, Developer Tools",
                ]
            )
            up = await client.post(
                "/api/profile/resume",
                headers=headers,
                files={"file": ("priya_resume.pdf", resume_bytes, "application/pdf")},
            )
            assert up.status_code == 200
            data = up.json()
            assert data["extraction_status"] == "success"
            ex = data["extracted"]
            assert ex["full_name"] == "Priya Nair"
            assert "NIT Surathkal" in ex["college_university"]
            assert ex["graduation_year"] == 2026
            assert "Python" in ex["skills"]
            assert "Bryckel.ai" in ex["companies"]
            assert any("StartupReach" in p["name"] for p in ex["projects"])
            assert "AI Startups" in ex["interests"]

            # Verify PDF stored privately on disk
            saved_files = list(Path(tmpdir).rglob("*.pdf"))
            assert len(saved_files) == 1

            # 6. Confirm & save edited profile
            put_res = await client.put(
                "/api/profile",
                headers=headers,
                json={
                    "full_name": "Priya Nair",
                    "email": "priya@example.com",
                    "education": ex["education"],
                    "college_university": ex["college_university"],
                    "degree": ex["degree"],
                    "graduation_year": ex["graduation_year"],
                    "skills": ex["skills"],
                    "work_experience": ex["work_experience"],
                    "companies": ex["companies"],
                    "job_titles": ex["job_titles"],
                    "projects": ex["projects"],
                    "technologies": ex["technologies"],
                    "interests": ex["interests"],
                    "preferred_roles": ["AI Engineer Intern", "Backend Intern"],
                    "preferred_locations": ["Bengaluru", "Remote"],
                    "career_goals": "Join an early-stage AI startup in India.",
                },
            )
            assert put_res.status_code == 200
            saved_profile = put_res.json()
            assert saved_profile["profile_completed"] is True
            assert saved_profile["has_resume"] is True
            assert "resume_storage_path" not in saved_profile
            assert saved_profile["preferred_roles"] == ["AI Engineer Intern", "Backend Intern"]
