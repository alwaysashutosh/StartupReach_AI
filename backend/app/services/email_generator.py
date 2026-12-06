"""Grounded, modular cold-email generation engine with zero paid API dependency."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.config import Settings
from app.models.entities import GeneratedEmailResponse
from app.services.csv_cleaning import EMAIL_REGEX
from app.services.matching_engine import (
    _collect_candidate_skills,
    _extract_opportunity_skills,
    _tokenize,
)


IGNORED_NOTES_SNIPPETS = (
    "partial screenshot",
    "company name not shown",
    "email not visible",
    "cropped",
    "not visible",
    "apply via",
    "no email shown",
    "also posted:",
)


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", (text or "").strip()))


def _clean_list(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(v).strip() for v in values if str(v).strip()]


def _pick_relevant_experience(
    profile: dict[str, Any],
    opp_tokens: set[str],
) -> dict[str, Any] | None:
    experiences = profile.get("work_experience") or []
    best: dict[str, Any] | None = None
    best_overlap = -1
    for exp in experiences:
        title = (exp.get("job_title") or "").strip()
        company = (exp.get("company") or "").strip()
        if not title and not company:
            continue
        blob = f"{title} {company} {' '.join(exp.get('highlights') or [])}"
        overlap = len(_tokenize(blob) & opp_tokens)
        if overlap > best_overlap:
            best_overlap = overlap
            best = exp
    return best


def _pick_relevant_project(
    profile: dict[str, Any],
    opp_tokens: set[str],
    opp_skills_lower: set[str],
) -> dict[str, Any] | None:
    projects = profile.get("projects") or []
    best: dict[str, Any] | None = None
    best_score = -1
    for proj in projects:
        name = (proj.get("name") or "").strip()
        desc = (proj.get("description") or "").strip()
        if not name and not desc:
            continue
        techs = {str(t).strip().lower() for t in (proj.get("technologies") or []) if str(t).strip()}
        score = len(_tokenize(f"{name} {desc}") & opp_tokens) + (2 * len(techs & opp_skills_lower))
        if score > best_score:
            best_score = score
            best = proj
    return best


def _build_greeting(company_name: str, contact_type: str) -> str:
    clean_co = company_name or "there"
    if contact_type == "HR":
        return f"Dear {clean_co} HR Team,"
    if contact_type == "Recruiter":
        return f"Hi {clean_co} Recruiting Team,"
    if contact_type == "Careers":
        return f"Dear {clean_co} Hiring Team,"
    return f"Hello {clean_co} Team,"


def _build_subject(
    role: str,
    company_name: str,
    full_name: str,
    contact_type: str,
    matching_skills: list[str],
    variant: int,
) -> str:
    skills_snippet = " & ".join(matching_skills[:2])
    if contact_type == "Careers":
        options = [
            f"Application for {role} at {company_name} — {full_name}",
            f"{full_name} — Application for {role} ({company_name})",
        ]
    elif contact_type in {"HR", "Recruiter"}:
        options = [
            f"Interest in {role} at {company_name}" + (f" ({skills_snippet})" if skills_snippet else ""),
            f"{role} Opportunity at {company_name} — {full_name}",
            f"Candidate Inquiry: {role} at {company_name}",
        ]
    else:
        options = [
            f"Regarding {role} opening at {company_name} — {full_name}",
            f"{role} at {company_name} — Brief Introduction ({full_name})",
        ]
    return options[variant % len(options)]


def _build_intro_sentence(
    full_name: str,
    profile: dict[str, Any],
    role: str,
    company_name: str,
    contact_type: str,
    variant: int,
) -> str:
    degree = (profile.get("degree") or "").strip()
    college = (profile.get("college_university") or "").strip()
    grad_year = profile.get("graduation_year")

    # Fall back to first education item if top-level fields are blank
    if not degree and not college and (profile.get("education") or []):
        first_ed = profile["education"][0]
        degree = (first_ed.get("degree") or "").strip()
        college = (first_ed.get("institution") or "").strip()
        grad_year = grad_year or first_ed.get("graduation_year")

    edu_parts: list[str] = []
    if degree:
        edu_parts.append(degree)
    if college:
        edu_parts.append(f"at {college}")
    if grad_year:
        edu_parts.append(f"(Class of {grad_year})")
    edu_phrase = " ".join(edu_parts)

    if contact_type == "Careers":
        if edu_phrase:
            return f"I am {full_name}, pursuing {edu_phrase}, writing to apply for the {role} position at {company_name}."
        return f"I am {full_name}, writing to express my interest in the {role} role at {company_name}."

    if variant % 2 == 1 and edu_phrase:
        return f"My name is {full_name} ({edu_phrase}), and I am reaching out regarding the {role} opening at {company_name}."
    if edu_phrase:
        return f"I am {full_name}, a {edu_phrase} student, reaching out about the {role} role at {company_name}."
    return f"My name is {full_name}, and I am reaching out regarding the {role} opening at {company_name}."


def _build_evidence_paragraph(
    profile: dict[str, Any],
    opp: dict[str, Any],
    matching_skills: list[str],
) -> str:
    opp_tokens = _tokenize(f"{opp.get('role', '')} {opp.get('notes', '')}")
    opp_skills_lower = {s.lower() for s in _extract_opportunity_skills(opp)}

    exp = _pick_relevant_experience(profile, opp_tokens)
    proj = _pick_relevant_project(profile, opp_tokens, opp_skills_lower)

    cand_skills_all = _clean_list(profile.get("skills")) + [
        t for t in _clean_list(profile.get("technologies")) if t not in _clean_list(profile.get("skills"))
    ]
    skills_to_cite = matching_skills[:4] if matching_skills else cand_skills_all[:4]

    sentences: list[str] = []

    if exp:
        title = (exp.get("job_title") or "").strip()
        company = (exp.get("company") or "").strip()
        highlights = _clean_list(exp.get("highlights"))
        if title and company:
            exp_line = f"Previously, I worked as {title} at {company}"
        elif title:
            exp_line = f"In my recent role as {title}"
        else:
            exp_line = f"During my experience at {company}"
        if highlights:
            first_hl = highlights[0].rstrip(".")
            if len(first_hl) <= 110:
                exp_line += f", where I {first_hl[0].lower() + first_hl[1:]}" if len(first_hl) > 1 else ""
        sentences.append(exp_line + ".")

    if proj:
        p_name = (proj.get("name") or "").strip()
        p_desc = (proj.get("description") or "").strip().rstrip(".")
        p_techs = _clean_list(proj.get("technologies"))[:3]
        if p_name and p_techs:
            proj_line = f"I also built {p_name} using {', '.join(p_techs)}"
        elif p_name:
            proj_line = f"I recently built {p_name}"
        else:
            proj_line = "I have built hands-on technical projects"
        if p_desc and len(p_desc) <= 95 and p_desc.lower() not in proj_line.lower():
            proj_line += f" — {p_desc[0].lower() + p_desc[1:]}"
        sentences.append(proj_line + ".")

    if skills_to_cite:
        if sentences:
            sentences.append(f"My core toolkit includes {', '.join(skills_to_cite)}.")
        else:
            sentences.append(
                f"I have hands-on experience working with {', '.join(skills_to_cite)} and can contribute quickly in a practical engineering environment."
            )

    if not sentences:
        preferred = _clean_list(profile.get("preferred_roles"))
        if preferred:
            sentences.append(
                f"I am actively preparing for {preferred[0]} responsibilities and eager to contribute to real production work."
            )

    return " ".join(sentences)


def _build_motivation_paragraph(
    profile: dict[str, Any],
    company: dict[str, Any],
    opp: dict[str, Any],
    custom_focus: str,
) -> str:
    company_name = company.get("company_name") or opp.get("company_name") or "your team"
    role = opp.get("role") or opp.get("role_title") or "this role"
    location = (opp.get("location") or "").strip()
    work_mode = opp.get("work_mode", "unspecified")
    comp_desc = (company.get("description") or "").strip().rstrip(".")
    raw_notes = (opp.get("notes") or "").strip()

    parts: list[str] = []

    if comp_desc:
        parts.append(f"{company_name}'s work ({comp_desc}) aligns closely with what I want to build next.")
    else:
        interests = _clean_list(profile.get("interests"))
        career_goals = (profile.get("career_goals") or "").strip().rstrip(".")
        if interests:
            parts.append(
                f"Given my interest in {', '.join(interests[:2])}, the {role} opening at {company_name} stands out as a strong fit."
            )
        elif career_goals and len(career_goals) <= 130:
            parts.append(f"The {role} role at {company_name} fits my goal to {career_goals[0].lower() + career_goals[1:]}.")
        else:
            parts.append(f"I am particularly interested in contributing to the {role} team at {company_name}.")

    # Grounded location / batch / informative notes mention
    grad_year = profile.get("graduation_year")
    eligible_batches = opp.get("eligible_batches") or []
    logistics: list[str] = []
    if grad_year and grad_year in eligible_batches:
        logistics.append(f"as a {grad_year} graduate")
    if work_mode == "remote":
        logistics.append("available for remote collaboration")
    elif location and location.lower() not in {"not stated", "not shown", "unspecified"}:
        logistics.append(f"comfortable working in {location}")

    if logistics:
        parts.append(f"I am {' and '.join(logistics)}.")

    if raw_notes and not any(snip in raw_notes.lower() for snip in IGNORED_NOTES_SNIPPETS) and len(raw_notes) <= 110:
        parts.append(f"I also noted the role context ({raw_notes.rstrip('.')}).")

    if custom_focus.strip():
        clean_focus = custom_focus.strip().rstrip(".")
        parts.append(f"Specifically, I would like to highlight: {clean_focus}.")

    return " ".join(parts)


def _build_cta(contact_type: str, full_name: str, email: str, variant: int) -> str:
    if contact_type == "Careers":
        cta = "I have attached/prepared my resume for your review and would welcome the chance to discuss how I can contribute."
    elif contact_type in {"HR", "Recruiter"}:
        cta = (
            "Would you be open to a brief 10-minute call or sharing next steps for the interview process?"
            if variant % 2 == 0
            else "I would appreciate the opportunity to share my resume and discuss how my background aligns with this role."
        )
    else:
        cta = "If this opening is still active, I would be grateful if you could point me to the right hiring contact or next steps."

    closing = f"Thank you for your time,\n{full_name}"
    if email:
        closing += f"\n{email}"
    return f"{cta}\n\n{closing}"


async def _try_local_llm_refine(
    subject: str,
    body: str,
    settings: Settings,
) -> tuple[str, str, str] | None:
    """Optional local Ollama refinement if explicitly enabled; fails gracefully to structured draft."""
    if not settings.local_llm_enabled:
        return None
    prompt = (
        "Polish the grammar and flow of this cold outreach email without adding ANY new facts, companies, "
        "skills, projects, or metrics, and keep it between 120 and 180 words.\n\n"
        f"Subject: {subject}\n\n{body}\n\n"
        "Return exact format:\nSUBJECT: <subject>\nBODY:\n<body>"
    )
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            )
            if resp.status_code != 200:
                return None
            raw = resp.json().get("response", "")
            if "SUBJECT:" in raw and "BODY:" in raw:
                subj_part, body_part = raw.split("BODY:", 1)
                new_subj = subj_part.replace("SUBJECT:", "", 1).strip()
                new_body = body_part.strip()
                if new_subj and 60 <= count_words(new_body) <= 230:
                    return new_subj, new_body, f"local_ollama_{settings.ollama_model}"
    except Exception:
        return None
    return None


async def generate_personalized_email(
    *,
    user: dict[str, Any],
    profile: dict[str, Any] | None,
    company: dict[str, Any],
    opportunity: dict[str, Any],
    contact: dict[str, Any] | None,
    recipient_email: str,
    variant: int,
    custom_focus: str,
    settings: Settings,
) -> GeneratedEmailResponse:
    """Generate a grounded, concise (120-180 words target) cold outreach email."""
    prof = profile or {}
    full_name = (prof.get("full_name") or user.get("full_name") or "Candidate").strip()
    sender_email = (prof.get("email") or user.get("email") or "").strip()

    company_name = (
        company.get("company_name")
        or opportunity.get("company_name")
        or opportunity.get("raw_company")
        or "your company"
    ).strip()
    role = (opportunity.get("role") or opportunity.get("role_title") or "the open role").strip()
    contact_type = (contact or {}).get("contact_type") or "Unknown"
    verification_status = (contact or {}).get("verification_status") or "Unverified"

    warnings: list[str] = []
    if not EMAIL_REGEX.match(recipient_email.lower().strip()):
        raise ValueError("Recipient email does not have valid email syntax.")

    if contact is None or verification_status == "Unverified":
        warnings.append(
            "Contact verification status is Unverified. Verify the recipient address independently before any future outreach."
        )
    elif verification_status == "Syntax valid":
        warnings.append(
            "Recipient email is Syntax valid only; this does not confirm mailbox deliverability."
        )

    cand_skills = _collect_candidate_skills(prof)
    opp_skills = _extract_opportunity_skills(opportunity)
    matching_skills = [
        req
        for req in opp_skills
        if req.lower() in cand_skills
        or any(req.lower() in ck or ck in req.lower() for ck in cand_skills if len(ck) >= 3)
    ]

    if not cand_skills and not (prof.get("work_experience") or []) and not (prof.get("projects") or []):
        warnings.append(
            "Your profile has limited skills, projects, or experience. Add details in Profile & Resume for stronger personalization."
        )

    subject = _build_subject(role, company_name, full_name, contact_type, matching_skills, variant)
    greeting = _build_greeting(company_name, contact_type)
    intro = _build_intro_sentence(full_name, prof, role, company_name, contact_type, variant)
    evidence = _build_evidence_paragraph(prof, opportunity, matching_skills)
    motivation = _build_motivation_paragraph(prof, company, opportunity, custom_focus)
    cta_block = _build_cta(contact_type, full_name, sender_email, variant)

    paragraphs = [p for p in (greeting, intro, evidence, motivation, cta_block) if p.strip()]
    body = "\n\n".join(paragraphs)
    generation_method = "structured_personalization_v1"

    llm_refined = await _try_local_llm_refine(subject, body, settings)
    if llm_refined is not None:
        subject, body, generation_method = llm_refined

    return GeneratedEmailResponse(
        opportunity_id=opportunity["id"],
        company_id=company["id"],
        contact_id=(contact or {}).get("id"),
        company_name=company_name,
        role=role,
        recipient_email=recipient_email.lower().strip(),
        contact_type=contact_type,
        contact_verification_status=verification_status,
        subject=subject,
        body=body,
        word_count=count_words(body),
        generation_method=generation_method,
        warnings=warnings,
    )
