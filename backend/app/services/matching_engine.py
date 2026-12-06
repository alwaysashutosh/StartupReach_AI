"""Weighted rule/NLP matching engine between confirmed candidate profiles and opportunities.

Weights:
- Technical skills: 30%
- Role relevance: 25%
- Experience: 20%
- Career interests: 15%
- Location preference: 10%
"""

from __future__ import annotations

import re
from typing import Any

from app.models.entities import FactorScoreBreakdown, OpportunityMatchItem


WEIGHTS = {
    "technical_skills": 0.30,
    "role_relevance": 0.25,
    "experience": 0.20,
    "career_interests": 0.15,
    "location_preference": 0.10,
}

ROLE_FAMILY_SKILLS: list[tuple[tuple[str, ...], list[str]]] = [
    (
        ("ai", "ml", "llm", "machine learning", "deep learning", "nlp", "data science", "gen ai", "genai"),
        ["Python", "Machine Learning", "LLMs", "NLP", "PyTorch", "TensorFlow", "Scikit-learn", "RAG"],
    ),
    (
        ("data analyst", "data analytics", "analytics", "business analyst", "bi "),
        ["SQL", "Python", "Excel", "Power BI", "Pandas", "Data Analysis", "Tableau"],
    ),
    (
        ("frontend", "front-end", "react", "ui ", "web developer"),
        ["React", "JavaScript", "TypeScript", "HTML", "CSS", "Tailwind CSS", "Vite"],
    ),
    (
        ("backend", "back-end", "python", "django", "fastapi", "node", "api"),
        ["Python", "FastAPI", "Django", "Node.js", "SQL", "MongoDB", "PostgreSQL", "REST API"],
    ),
    (
        ("full stack", "full-stack", "fullstack"),
        ["React", "Node.js", "Python", "JavaScript", "MongoDB", "PostgreSQL", "REST API", "Git"],
    ),
    (
        ("software developer", "software engineer", "sde", "swe", "developer"),
        ["Python", "Java", "C++", "JavaScript", "SQL", "Git", "REST API"],
    ),
    (
        ("qa", "quality assurance", "testing", "test engineer", "sdet"),
        ["Python", "JavaScript", "Git", "CI/CD", "REST API", "SQL"],
    ),
    (
        ("devops", "cloud", "sre", "platform"),
        ["Docker", "Kubernetes", "Linux", "AWS", "GCP", "CI/CD", "Python"],
    ),
    (
        ("product", "growth", "founder's office", "founders office"),
        ["Product Management", "Data Analysis", "SQL", "Excel", "Figma", "Growth"],
    ),
]

EXPLICIT_TECH_KEYWORDS: tuple[str, ...] = (
    "Python",
    "JavaScript",
    "TypeScript",
    "Java",
    "C++",
    "Go",
    "Rust",
    "SQL",
    "React",
    "Next.js",
    "Node.js",
    "FastAPI",
    "Django",
    "Flask",
    "MongoDB",
    "PostgreSQL",
    "MySQL",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "Pandas",
    "NumPy",
    "NLP",
    "LLMs",
    "Machine Learning",
    "Deep Learning",
    "RAG",
    "Power BI",
    "Excel",
    "Tableau",
    "Figma",
    "Git",
    "REST API",
    "HTML",
    "CSS",
)

STOP_WORDS = frozenset(
    {
        "intern",
        "internship",
        "trainee",
        "fresher",
        "associate",
        "junior",
        "senior",
        "lead",
        "and",
        "or",
        "for",
        "in",
        "the",
        "of",
        "with",
        "to",
        "a",
    }
)


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9+#.]+", (text or "").lower())
        if len(tok) > 1 and tok not in STOP_WORDS
    }


def _extract_opportunity_skills(opp: dict[str, Any]) -> list[str]:
    blob = f"{opp.get('role', '')} {opp.get('notes', '')}"
    found: list[str] = []
    seen: set[str] = set()

    for term in EXPLICIT_TECH_KEYWORDS:
        pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)
        if pat.search(blob) and term.lower() not in seen:
            found.append(term)
            seen.add(term.lower())

    role_lower = (opp.get("role") or "").lower()
    for triggers, skills in ROLE_FAMILY_SKILLS:
        if any(trig in role_lower for trig in triggers):
            for sk in skills:
                if sk.lower() not in seen:
                    found.append(sk)
                    seen.add(sk.lower())

    return found


def _collect_candidate_skills(profile: dict[str, Any]) -> dict[str, str]:
    """Return mapping of lowercased skill -> canonical display skill."""
    skill_map: dict[str, str] = {}
    for s in profile.get("skills") or []:
        if s and str(s).strip():
            skill_map.setdefault(str(s).strip().lower(), str(s).strip())
    for t in profile.get("technologies") or []:
        if t and str(t).strip():
            skill_map.setdefault(str(t).strip().lower(), str(t).strip())
    for proj in profile.get("projects") or []:
        for t in proj.get("technologies") or []:
            if t and str(t).strip():
                skill_map.setdefault(str(t).strip().lower(), str(t).strip())
    return skill_map


def _score_technical_skills(
    candidate_skills: dict[str, str],
    opp_skills: list[str],
) -> tuple[float, list[str], list[str]]:
    if not candidate_skills:
        return 0.0, [], opp_skills[:6]
    if not opp_skills:
        return 35.0 if len(candidate_skills) >= 3 else 20.0, [], []

    matching: list[str] = []
    missing: list[str] = []
    cand_keys = set(candidate_skills.keys())

    for req in opp_skills:
        req_lower = req.lower()
        # Check exact or substring skill match (e.g. "react.js" vs "react")
        matched = req_lower in cand_keys or any(
            req_lower in ck or ck in req_lower for ck in cand_keys if len(ck) >= 3
        )
        if matched:
            matching.append(req)
        else:
            missing.append(req)

    ratio = len(matching) / len(opp_skills)
    # Give strong credit when at least 3 key skills match
    boosted = min(1.0, ratio * 1.25) if len(matching) >= 2 else ratio
    return round(boosted * 100.0, 1), matching, missing[:6]


def _role_families_for(text: str) -> set[str]:
    lower = (text or "").lower()
    families: set[str] = set()
    for triggers, _ in ROLE_FAMILY_SKILLS:
        if any(t in lower for t in triggers):
            families.add(triggers[0])
    return families


def _score_role_relevance(profile: dict[str, Any], opp: dict[str, Any]) -> tuple[float, str]:
    preferred_roles = [r.strip() for r in (profile.get("preferred_roles") or []) if str(r).strip()]
    past_titles = [t.strip() for t in (profile.get("job_titles") or []) if str(t).strip()]
    career_goals = (profile.get("career_goals") or "").strip()

    if not preferred_roles and not past_titles and not career_goals:
        return 0.0, "No preferred roles or job titles provided in your profile."

    opp_role = opp.get("role") or ""
    opp_tokens = _tokenize(opp_role)
    opp_families = _role_families_for(opp_role)

    best_score = 0.0
    best_source = ""

    for target_role in preferred_roles + past_titles:
        target_tokens = _tokenize(target_role)
        target_families = _role_families_for(target_role)

        overlap = opp_tokens & target_tokens
        family_overlap = opp_families & target_families

        score = 0.0
        if target_role.lower() == opp_role.lower():
            score = 100.0
        elif family_overlap and overlap:
            score = min(95.0, 65.0 + 12.0 * len(overlap))
        elif family_overlap:
            score = 72.0
        elif overlap:
            score = min(80.0, (len(overlap) / max(len(opp_tokens), 1)) * 90.0)

        if score > best_score:
            best_score = score
            best_source = target_role

    if best_score < 50.0 and career_goals:
        goal_tokens = _tokenize(career_goals)
        goal_overlap = opp_tokens & goal_tokens
        if goal_overlap:
            goal_score = min(65.0, 35.0 + 15.0 * len(goal_overlap))
            if goal_score > best_score:
                best_score = goal_score
                best_source = "career goals"

    if best_score >= 70.0:
        explanation = f"Strong alignment with your target role ({best_source})."
    elif best_score >= 40.0:
        explanation = f"Partial alignment with {best_source}."
    else:
        explanation = "Limited direct overlap with your stated preferred roles."

    return round(best_score, 1), explanation


def _score_experience(profile: dict[str, Any], opp: dict[str, Any]) -> float:
    work_exp = profile.get("work_experience") or []
    projects = profile.get("projects") or []
    grad_year = profile.get("graduation_year")
    eligible_batches = opp.get("eligible_batches") or []

    if not work_exp and not projects:
        return 0.0

    opp_tokens = _tokenize(f"{opp.get('role', '')} {opp.get('notes', '')}")
    opp_families = _role_families_for(opp.get("role", ""))

    # Work experience relevance (0..50)
    exp_score = 0.0
    if work_exp:
        exp_score = 25.0
        for item in work_exp:
            blob = f"{item.get('job_title', '')} {' '.join(item.get('highlights') or [])}"
            if (_tokenize(blob) & opp_tokens) or (_role_families_for(blob) & opp_families):
                exp_score = 50.0
                break

    # Project relevance (0..35)
    proj_score = 0.0
    if projects:
        proj_score = 18.0
        for proj in projects:
            blob = f"{proj.get('name', '')} {proj.get('description', '')} {' '.join(proj.get('technologies') or [])}"
            if (_tokenize(blob) & opp_tokens) or (_role_families_for(blob) & opp_families):
                proj_score = 35.0
                break

    # Batch eligibility bonus (0..15)
    batch_score = 0.0
    if grad_year and eligible_batches:
        batch_score = 15.0 if grad_year in eligible_batches else 0.0
    elif not eligible_batches:
        batch_score = 8.0

    return round(min(100.0, exp_score + proj_score + batch_score), 1)


def _score_career_interests(profile: dict[str, Any], opp: dict[str, Any]) -> float:
    interests = [str(i).strip() for i in (profile.get("interests") or []) if str(i).strip()]
    career_goals = (profile.get("career_goals") or "").strip()
    if not interests and not career_goals:
        return 0.0

    interest_blob = f"{' '.join(interests)} {career_goals}"
    interest_tokens = _tokenize(interest_blob)
    interest_families = _role_families_for(interest_blob)

    opp_blob = f"{opp.get('role', '')} {opp.get('company_name', '')} {opp.get('notes', '')}"
    opp_tokens = _tokenize(opp_blob)
    opp_families = _role_families_for(opp_blob)

    token_overlap = interest_tokens & opp_tokens
    family_overlap = interest_families & opp_families

    if family_overlap and token_overlap:
        return 95.0
    if family_overlap:
        return 78.0
    if token_overlap:
        return round(min(85.0, 40.0 + 20.0 * len(token_overlap)), 1)
    return 15.0


def _score_location(profile: dict[str, Any], opp: dict[str, Any]) -> tuple[float, str]:
    preferred = [str(loc).strip() for loc in (profile.get("preferred_locations") or []) if str(loc).strip()]
    if not preferred:
        return 0.0, "No preferred locations set in your profile."

    pref_lower = {p.lower() for p in preferred}
    opp_locs = [str(l).strip() for l in (opp.get("locations") or []) if str(l).strip()]
    opp_locs_lower = {l.lower() for l in opp_locs}
    work_mode = opp.get("work_mode", "unspecified")

    if work_mode == "remote" or "remote" in opp_locs_lower:
        if "remote" in pref_lower or "anywhere" in pref_lower or "india" in pref_lower:
            return 100.0, "Remote role matches your Remote preference."
        return 65.0, "Remote role (flexible location)."

    overlap = pref_lower & opp_locs_lower
    if overlap:
        matched_city = next(l for l in opp_locs if l.lower() in overlap)
        return 100.0, f"Matches your preferred location ({matched_city})."

    if work_mode == "hybrid":
        return 40.0, f"Hybrid role in {opp.get('location') or 'unspecified city'}."

    if not opp_locs:
        return 25.0, "Opportunity location not specified."

    return 10.0, f"Location ({opp.get('location')}) differs from your preferences."


def profile_completeness_warnings(profile: dict[str, Any]) -> list[str]:
    """Identify missing profile sections that limit match accuracy."""
    warnings: list[str] = []
    if not _collect_candidate_skills(profile):
        warnings.append("Add technical skills to unlock the 30% skills score.")
    if not (profile.get("preferred_roles") or profile.get("job_titles")):
        warnings.append("Add preferred roles to unlock the 25% role relevance score.")
    if not (profile.get("work_experience") or profile.get("projects")):
        warnings.append("Add work experience or projects to unlock the 20% experience score.")
    if not (profile.get("interests") or profile.get("career_goals")):
        warnings.append("Add career interests or goals to unlock the 15% interest score.")
    if not profile.get("preferred_locations"):
        warnings.append("Add preferred locations to unlock the 10% location score.")
    return warnings


def score_opportunity(profile: dict[str, Any], opp: dict[str, Any]) -> OpportunityMatchItem:
    """Compute weighted 0-100 match score and transparent explanations for one opportunity."""
    candidate_skills = _collect_candidate_skills(profile)
    opp_skills = _extract_opportunity_skills(opp)

    skills_score, matching_skills, missing_skills = _score_technical_skills(candidate_skills, opp_skills)
    role_score, role_explanation = _score_role_relevance(profile, opp)
    exp_score = _score_experience(profile, opp)
    interest_score = _score_career_interests(profile, opp)
    loc_score, loc_explanation = _score_location(profile, opp)

    skills_w = round(skills_score * WEIGHTS["technical_skills"], 2)
    role_w = round(role_score * WEIGHTS["role_relevance"], 2)
    exp_w = round(exp_score * WEIGHTS["experience"], 2)
    interest_w = round(interest_score * WEIGHTS["career_interests"], 2)
    loc_w = round(loc_score * WEIGHTS["location_preference"], 2)

    overall = round(min(100.0, max(0.0, skills_w + role_w + exp_w + interest_w + loc_w)), 1)

    reasons: list[str] = []
    if matching_skills:
        reasons.append(f"Skills match: {', '.join(matching_skills[:4])}")
    if role_score >= 60.0:
        reasons.append(role_explanation.rstrip("."))
    if loc_score >= 65.0:
        reasons.append(loc_explanation.rstrip("."))
    if exp_score >= 60.0:
        reasons.append("Relevant project/experience background")
    if not reasons:
        reasons.append("Low overlap with your current profile; update skills or preferences to refine")

    return OpportunityMatchItem(
        opportunity_id=opp["id"],
        company_id=opp["company_id"],
        company_name=opp.get("company_name") or opp.get("raw_company") or "Unknown Company",
        role=opp.get("role") or opp.get("role_title") or "Unspecified Role",
        location=opp.get("location") or opp.get("raw_location") or "Unspecified",
        locations=opp.get("locations") or [],
        work_mode=opp.get("work_mode", "unspecified"),
        compensation=opp.get("compensation") or opp.get("raw_compensation") or "Not specified",
        batch_eligible=opp.get("batch_eligible") or opp.get("raw_batch_eligible") or "Not specified",
        eligible_batches=opp.get("eligible_batches") or [],
        notes=opp.get("notes") or opp.get("raw_notes") or "",
        contact_count=opp.get("contact_count", 0),
        is_saved=bool(opp.get("is_saved", False)),
        overall_score=overall,
        factor_scores=FactorScoreBreakdown(
            technical_skills=skills_score,
            technical_skills_weighted=skills_w,
            role_relevance=role_score,
            role_relevance_weighted=role_w,
            experience=exp_score,
            experience_weighted=exp_w,
            career_interests=interest_score,
            career_interests_weighted=interest_w,
            location_preference=loc_score,
            location_preference_weighted=loc_w,
        ),
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        role_relevance_explanation=role_explanation,
        location_compatibility=loc_explanation,
        recommendation_reason="; ".join(reasons) + ".",
    )
