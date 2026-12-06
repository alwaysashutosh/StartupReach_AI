"""PyMuPDF text extraction, private storage, and rule/NLP resume intelligence."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

from app.models.entities import (
    EducationItem,
    ExperienceItem,
    ExtractedResumeData,
    ProjectItem,
)


class ResumeValidationError(ValueError):
    """Raised when an uploaded resume file fails validation or text extraction."""


SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "profile", "about", "career objective", "objective"),
    "education": ("education", "academic background", "academics", "qualifications"),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "internships",
        "internship experience",
        "employment",
    ),
    "projects": ("projects", "personal projects", "academic projects", "key projects"),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
    ),
    "interests": ("interests", "areas of interest", "hobbies", "domains of interest"),
    "other": (
        "achievements",
        "awards",
        "certifications",
        "publications",
        "extracurricular",
        "positions of responsibility",
        "leadership",
    ),
}

CANONICAL_TECH_TERMS: tuple[str, ...] = (
    "Python",
    "JavaScript",
    "TypeScript",
    "Java",
    "C++",
    "C#",
    "Go",
    "Rust",
    "SQL",
    "HTML",
    "CSS",
    "React",
    "Next.js",
    "Vite",
    "Vue.js",
    "Angular",
    "Tailwind CSS",
    "Node.js",
    "Express.js",
    "FastAPI",
    "Django",
    "Flask",
    "Spring Boot",
    "GraphQL",
    "REST API",
    "MongoDB",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "Redis",
    "Firebase",
    "Supabase",
    "Docker",
    "Kubernetes",
    "AWS",
    "Google Cloud",
    "GCP",
    "Azure",
    "Cloud Run",
    "Linux",
    "Git",
    "GitHub Actions",
    "CI/CD",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "Pandas",
    "NumPy",
    "Hugging Face",
    "Sentence Transformers",
    "LangChain",
    "spaCy",
    "PyMuPDF",
    "OpenCV",
    "NLP",
    "Machine Learning",
    "Deep Learning",
    "LLMs",
    "RAG",
    "Computer Vision",
    "Data Analysis",
    "Power BI",
    "Tableau",
    "Excel",
    "Figma",
    "Product Management",
    "Growth",
)

INTEREST_DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "AI & Machine Learning": ("machine learning", "deep learning", "llm", "nlp", "rag", "pytorch", "tensorflow", "ai "),
    "Full-Stack Web Engineering": ("react", "next.js", "fastapi", "node.js", "django", "full-stack", "full stack"),
    "Backend & Cloud Systems": ("backend", "microservice", "docker", "kubernetes", "cloud run", "gcp", "aws", "redis"),
    "Data Science & Analytics": ("data analysis", "pandas", "sql", "power bi", "tableau", "analytics"),
    "Early-Stage Startups & Product": ("startup", "founder", "0-to-1", "product management", "mvp", "growth"),
}

DEGREE_REGEX = re.compile(
    r"\b(B\.?\s?Tech|B\.?\s?E\.?|M\.?\s?Tech|M\.?\s?E\.?|B\.?\s?Sc|M\.?\s?Sc|"
    r"B\.?\s?C\.?\s?A|M\.?\s?C\.?\s?A|M\.?\s?B\.?\s?A|B\.?\s?Com|Ph\.?\s?D|"
    r"Bachelor(?:'s)?(?:\s+of\s+[A-Za-z &]+)?|Master(?:'s)?(?:\s+of\s+[A-Za-z &]+)?)\b",
    re.IGNORECASE,
)

INSTITUTION_REGEX = re.compile(
    r"(?:\b(?:IIT|NIT|IIIT|BITS|VIT|SRM|DTU|NSUT|IIM)\b[^\n,|]*|"
    r"[A-Z][A-Za-z0-9.&'\- ]+\b(?:University|Institute of Technology|Institute|College|School of [A-Za-z &]+))",
)

FIELD_OF_STUDY_REGEX = re.compile(
    r"\b(Computer Science(?: and Engineering)?|Artificial Intelligence(?: and Machine Learning)?|"
    r"Data Science|Information Technology|Electronics(?: and Communication)?|"
    r"Software Engineering|Mathematics|Business Administration|Economics)\b",
    re.IGNORECASE,
)

YEAR_REGEX = re.compile(r"\b(20[0-3]\d|199\d)\b")
DATE_RANGE_REGEX = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\s*[–\-—to]+\s*"
    r"(?:Present|Current|Ongoing|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4})|"
    r"\b20\d{2}\s*[–\-—to]+\s*(?:Present|Current|20\d{2})\b)",
    re.IGNORECASE,
)

ROLE_HINT_WORDS = (
    "intern",
    "engineer",
    "developer",
    "analyst",
    "scientist",
    "architect",
    "lead",
    "manager",
    "associate",
    "consultant",
    "researcher",
    "fellow",
    "designer",
)


@dataclass(frozen=True)
class ExtractedPDFResult:
    text: str
    page_count: int


def validate_and_extract_pdf(
    file_bytes: bytes,
    filename: str,
    content_type: str | None,
    max_bytes: int,
) -> ExtractedPDFResult:
    """Validate uploaded PDF bytes and extract clean reading-order text using PyMuPDF."""
    lower_name = (filename or "").lower().strip()
    if not lower_name.endswith(".pdf"):
        raise ResumeValidationError("Only PDF resumes (.pdf) are supported.")

    allowed_ct = {"application/pdf", "application/x-pdf", "application/octet-stream", "", None}
    if content_type and content_type.lower() not in allowed_ct:
        raise ResumeValidationError(f"Unsupported file content type: {content_type}. Please upload a PDF.")

    if not file_bytes:
        raise ResumeValidationError("Uploaded PDF file is empty.")

    if len(file_bytes) > max_bytes:
        mb = round(max_bytes / (1024 * 1024), 1)
        raise ResumeValidationError(f"Resume PDF exceeds the maximum allowed size of {mb} MB.")

    if not file_bytes.lstrip().startswith(b"%PDF-"):
        raise ResumeValidationError("File does not appear to be a valid PDF document.")

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ResumeValidationError("Could not open PDF file. It may be corrupted.") from exc

    try:
        if doc.needs_pass:
            raise ResumeValidationError("Password-protected PDFs are not supported. Please upload an unlocked PDF.")
        if doc.page_count == 0:
            raise ResumeValidationError("Uploaded PDF has zero pages.")

        page_texts: list[str] = []
        for page in doc:
            blocks = page.get_text("blocks")
            text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and (b[4] or "").strip()]
            if text_blocks:
                text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
                joined = "\n".join(b[4].strip() for b in text_blocks)
            else:
                joined = page.get_text("text").strip()
            if joined:
                page_texts.append(joined)

        full_text = "\n\n".join(page_texts)
        full_text = full_text.replace("\r\n", "\n").replace("\r", "\n")
        full_text = re.sub(r"-\n(?=[a-z])", "", full_text)
        full_text = re.sub(r"[ \t]+", " ", full_text)
        full_text = re.sub(r"\n{3,}", "\n\n", full_text).strip()

        if len(full_text) < 30:
            raise ResumeValidationError(
                "No selectable text was found in this PDF (it may be a scanned image). "
                "Please upload a text-based PDF or fill in your profile manually."
            )

        return ExtractedPDFResult(text=full_text, page_count=doc.page_count)
    finally:
        doc.close()


def save_private_resume(
    storage_dir: str | Path,
    user_id: str,
    file_bytes: bytes,
    gcs_bucket_name: str = "",
) -> str:
    """Persist resume bytes privately in GCS (when configured) or local user-scoped directory."""
    object_name = f"resumes/{user_id}/{uuid.uuid4()}.pdf"
    bucket_name = (gcs_bucket_name or "").strip()
    if bucket_name:
        from google.cloud import storage

        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(object_name)
        blob.upload_from_string(file_bytes, content_type="application/pdf")
        return f"gs://{bucket_name}/{object_name}"

    base = Path(storage_dir).resolve()
    user_dir = base / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    target = user_dir / f"{uuid.uuid4()}.pdf"
    target.write_bytes(file_bytes)
    return str(target)


def _match_section_heading(line: str) -> str | None:
    cleaned = re.sub(r"[:|\-–—•]+$", "", line.strip()).strip().lower()
    if not cleaned or len(cleaned) > 45:
        return None
    for section, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return section
    return None


def _split_into_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched = _match_section_heading(line)
        if matched:
            current = matched
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _extract_tech_terms(text: str) -> list[str]:
    found: list[str] = []
    seen_lower: set[str] = set()
    for term in CANONICAL_TECH_TERMS:
        pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)
        if pattern.search(text) and term.lower() not in seen_lower:
            found.append(term)
            seen_lower.add(term.lower())
    return found


def _extract_name(header_lines: list[str], fallback_name: str = "") -> str:
    skip_tokens = ("resume", "curriculum vitae", "cv", "http", "www.", "@", "linkedin", "github", "+91")
    for line in header_lines[:6]:
        lower = line.lower()
        if any(tok in lower for tok in skip_tokens):
            continue
        if re.search(r"\d{4,}", line):
            continue
        words = [w for w in re.split(r"\s+", line.strip()) if w]
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.\-']+$", w) for w in words):
            return " ".join(w.capitalize() if w.isupper() else w for w in words)
    return fallback_name


def _extract_skills(sections: dict[str, list[str]], full_text: str) -> tuple[list[str], list[str]]:
    technologies = _extract_tech_terms(full_text)
    skills: list[str] = list(technologies)
    seen = {s.lower() for s in skills}

    for line in sections.get("skills", []):
        stripped = re.sub(r"^[A-Za-z &/]+:\s*", "", line)
        for token in re.split(r"[,|•·/]+", stripped):
            clean = token.strip(" .-•\t")
            if 2 <= len(clean) <= 36 and not re.search(r"\d{4}", clean):
                if clean.lower() not in seen:
                    skills.append(clean)
                    seen.add(clean.lower())

    return skills[:35], technologies[:35]


def _extract_education(sections: dict[str, list[str]], full_text: str) -> list[EducationItem]:
    edu_lines = sections.get("education") or []
    search_blob = "\n".join(edu_lines) if edu_lines else full_text

    items: list[EducationItem] = []
    if edu_lines:
        # Group lines roughly per institution/degree mention
        current_chunk: list[str] = []
        chunks: list[list[str]] = []
        for line in edu_lines:
            if (INSTITUTION_REGEX.search(line) or DEGREE_REGEX.search(line)) and current_chunk:
                if any(INSTITUTION_REGEX.search(l) for l in current_chunk) and INSTITUTION_REGEX.search(line):
                    chunks.append(current_chunk)
                    current_chunk = [line]
                    continue
            current_chunk.append(line)
        if current_chunk:
            chunks.append(current_chunk)

        for chunk in chunks[:4]:
            blob = " ".join(chunk)
            inst_match = INSTITUTION_REGEX.search(blob)
            deg_match = DEGREE_REGEX.search(blob)
            field_match = FIELD_OF_STUDY_REGEX.search(blob)
            years = [int(y) for y in YEAR_REGEX.findall(blob)]
            if inst_match or deg_match:
                items.append(
                    EducationItem(
                        institution=inst_match.group(0).strip(" ,.-") if inst_match else "",
                        degree=deg_match.group(0).strip(" ,.-") if deg_match else "",
                        field_of_study=field_match.group(0).strip() if field_match else "",
                        graduation_year=max(years) if years else None,
                    )
                )
    else:
        inst_match = INSTITUTION_REGEX.search(search_blob)
        deg_match = DEGREE_REGEX.search(search_blob)
        field_match = FIELD_OF_STUDY_REGEX.search(search_blob)
        years = [int(y) for y in YEAR_REGEX.findall(search_blob)]
        if inst_match or deg_match:
            items.append(
                EducationItem(
                    institution=inst_match.group(0).strip(" ,.-") if inst_match else "",
                    degree=deg_match.group(0).strip(" ,.-") if deg_match else "",
                    field_of_study=field_match.group(0).strip() if field_match else "",
                    graduation_year=max(years) if years else None,
                )
            )
    return items


def _split_role_and_company(header_line: str) -> tuple[str, str]:
    cleaned = DATE_RANGE_REGEX.sub("", header_line).strip(" |–—-,")
    for sep in (" at ", " | ", " — ", " – ", " - "):
        if sep in cleaned:
            left, right = [part.strip() for part in cleaned.split(sep, 1)]
            left_is_role = any(w in left.lower() for w in ROLE_HINT_WORDS)
            right_is_role = any(w in right.lower() for w in ROLE_HINT_WORDS)
            if right_is_role and not left_is_role:
                return right, left
            return left, right
    if any(w in cleaned.lower() for w in ROLE_HINT_WORDS):
        return cleaned, ""
    return "", cleaned


def _extract_experience(sections: dict[str, list[str]]) -> list[ExperienceItem]:
    exp_lines = sections.get("experience") or []
    if not exp_lines:
        return []

    entries: list[ExperienceItem] = []
    current: ExperienceItem | None = None

    for line in exp_lines:
        is_bullet = line.startswith(("•", "-", "*", "▪"))
        date_match = DATE_RANGE_REGEX.search(line)
        has_role_or_sep = any(sep in line for sep in (" | ", " at ", " — ", " – ")) or any(
            w in line.lower() for w in ROLE_HINT_WORDS
        )

        if not is_bullet and (date_match or (has_role_or_sep and len(line) < 95)):
            if current is not None and (current.company or current.job_title):
                entries.append(current)
            duration = date_match.group(0).strip() if date_match else ""
            title, company = _split_role_and_company(line)
            current = ExperienceItem(
                company=company,
                job_title=title,
                duration=duration,
                highlights=[],
            )
        elif current is not None:
            bullet_text = line.lstrip("•-*▪ ").strip()
            if bullet_text:
                if not current.company and len(bullet_text) < 60 and not is_bullet:
                    current.company = bullet_text
                elif not current.job_title and any(w in bullet_text.lower() for w in ROLE_HINT_WORDS) and len(bullet_text) < 60:
                    current.job_title = bullet_text
                else:
                    current.highlights.append(bullet_text)

    if current is not None and (current.company or current.job_title):
        entries.append(current)

    return entries[:8]


def _extract_projects(sections: dict[str, list[str]]) -> list[ProjectItem]:
    proj_lines = sections.get("projects") or []
    if not proj_lines:
        return []

    projects: list[ProjectItem] = []
    current_name = ""
    current_desc: list[str] = []

    for line in proj_lines:
        is_bullet = line.startswith(("•", "-", "*", "▪"))
        if not is_bullet and len(line) <= 85 and (
            not current_name or "|" in line or "—" in line or "–" in line or not line.endswith(".")
        ):
            if current_name:
                desc_blob = " ".join(current_desc).strip()
                projects.append(
                    ProjectItem(
                        name=current_name,
                        description=desc_blob[:350],
                        technologies=_extract_tech_terms(f"{current_name} {desc_blob}"),
                    )
                )
            title_part = re.split(r"\s*[|—–]\s*", line, maxsplit=1)[0].strip()
            current_name = title_part
            trailing = line[len(title_part):].strip(" |—–")
            current_desc = [trailing] if trailing else []
        else:
            clean = line.lstrip("•-*▪ ").strip()
            if clean:
                current_desc.append(clean)

    if current_name:
        desc_blob = " ".join(current_desc).strip()
        projects.append(
            ProjectItem(
                name=current_name,
                description=desc_blob[:350],
                technologies=_extract_tech_terms(f"{current_name} {desc_blob}"),
            )
        )

    return projects[:8]


def _extract_interests(sections: dict[str, list[str]], full_text: str) -> list[str]:
    interests: list[str] = []
    seen: set[str] = set()

    for line in sections.get("interests", []):
        for token in re.split(r"[,|•·/]+", line):
            clean = token.strip(" .-•\t")
            if 2 <= len(clean) <= 45 and clean.lower() not in seen:
                interests.append(clean)
                seen.add(clean.lower())

    if not interests:
        lower_text = full_text.lower()
        for domain_label, keywords in INTEREST_DOMAIN_KEYWORDS.items():
            if sum(1 for kw in keywords if kw in lower_text) >= 2:
                interests.append(domain_label)

    return interests[:10]


def parse_resume_text(text: str, fallback_name: str = "") -> ExtractedResumeData:
    """Extract structured candidate entities from resume text using rules & lightweight NLP."""
    sections = _split_into_sections(text)
    full_name = _extract_name(sections.get("header", []), fallback_name=fallback_name)
    skills, technologies = _extract_skills(sections, text)
    education = _extract_education(sections, text)
    experience = _extract_experience(sections)
    projects = _extract_projects(sections)
    interests = _extract_interests(sections, text)

    primary_edu = education[0] if education else EducationItem()
    companies = []
    job_titles = []
    for item in experience:
        if item.company and item.company not in companies:
            companies.append(item.company)
        if item.job_title and item.job_title not in job_titles:
            job_titles.append(item.job_title)

    return ExtractedResumeData(
        full_name=full_name,
        education=education,
        college_university=primary_edu.institution,
        degree=primary_edu.degree,
        graduation_year=primary_edu.graduation_year,
        skills=skills,
        work_experience=experience,
        companies=companies,
        job_titles=job_titles,
        projects=projects,
        technologies=technologies,
        interests=interests,
    )
