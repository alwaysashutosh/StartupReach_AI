# StartupReach AI

AI-powered Indian startup discovery, hiring contact directory, weighted opportunity matching, and personalized cold outreach platform.

**Live Deployment (Google Cloud Run):** https://startupreach-ai-851040189109.asia-south1.run.app

---

## Architecture & Tech Stack

- **Frontend:** React + Vite (`frontend/`)
- **Backend:** Python FastAPI modular monolith (`backend/app/`)
- **Database:** MongoDB Atlas using `PyMongo Async` (`pymongo.AsyncMongoClient`)
- **Authentication & RBAC:** Argon2 password hashing (`pwdlib`), JWT (`PyJWT`), `candidate` and `admin` roles
- **Resume Parsing:** `PyMuPDF` (`pymupdf`) + Python regex & rule-based NLP extraction (zero paid AI APIs)
- **Matching Engine:** Weighted scoring (`30%` Technical Skills, `25%` Role Relevance, `20%` Experience & Batch Fit, `15%` Career Interests, `10%` Location Preference)
- **Email Generation & Delivery:** Local grounded personalization engine (`structured_personalization_v1` + optional local Ollama hook), plus Brevo/SMTP test delivery strictly locked to the authenticated user's own email address
- **Cloud Infrastructure:** Google Cloud Run (single multi-stage container serving SPA + FastAPI), Google Cloud Storage (private PDF resume bucket), Google Cloud Secret Manager

---

## Core Features

1. **Candidate Onboarding & Resume Intelligence:** Upload PDF resumes (max 5 MB), extract education, skills, experience, projects, and interests into an editable confirmation form.
2. **Idempotent CSV Ingestion (`scripts/ingest_csv.py`):** Normalizes `Openings_Sheet.csv` into separate `companies`, `opportunities`, and `contacts` collections while preserving all 7 original columns including `Notes`.
3. **Discover Opportunities & Weighted Ranking:** Ranks openings `0–100` with factor breakdowns, matching/unmatched skill chips, filters, and saved bookmarks.
4. **Company & Hiring Contact Directory:** Conservative contact classification (`HR`, `Recruiter`, `Careers`, `General company contact`, `Unknown`) and honest verification status (`Unverified`, `Syntax valid`, `Domain checked`, `Verified`).
5. **Email Studio & Outreach Tracker:** Generate concise 120–180 word grounded drafts, manage draft statuses, send safe test emails strictly to your own inbox, and track follow-ups, dates, and notes.
6. **Admin Operations & Curation:** Role-protected dashboard for aggregate metrics, company metadata enrichment, passive DNS MX domain checks, CSV sync, and user role management.

---

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` at the repository root and configure `MONGODB_URI`, `JWT_SECRET_KEY`, and optional `ADMIN_EMAILS`, `GCS_BUCKET_NAME`, and `SMTP_*` values.

### 2. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Ingest Dataset
```powershell
# Dry-run validation
python scripts/ingest_csv.py

# Commit to MongoDB Atlas
python scripts/ingest_csv.py --commit
```

### 4. Frontend
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 5. Promote an Admin User
```powershell
python scripts/promote_admin.py --email your-email@example.com
```

---

## Verification Tests

```powershell
cd backend
pytest tests/test_resume_profile.py tests/test_phase3_smoke.py tests/test_phase4_emails.py tests/test_phase5_outreach.py tests/test_admin_flow.py -v
```
