"""Unit tests for deterministic CSV cleaning and normalization."""

from app.services.csv_cleaning import (
    clean_company_name,
    parse_batches,
    parse_compensation,
    parse_emails,
    parse_location,
)


def test_parse_emails_multi_and_never_founder():
    raw = "hr@thefastway.in, recruiter.chinmaya@aticanlabs.com, vinish@bryckel.ai"
    parsed = parse_emails(raw)
    assert len(parsed) == 3

    by_email = {p.email: p for p in parsed}
    assert by_email["hr@thefastway.in"].classification == "hr_or_generic"
    assert by_email["recruiter.chinmaya@aticanlabs.com"].classification == "hr_or_generic"
    assert by_email["vinish@bryckel.ai"].classification == "named_unverified_contact"
    assert all(p.is_founder_verified is False for p in parsed)


def test_parse_emails_free_provider_and_empty():
    assert parse_emails("") == []
    parsed = parse_emails("consultant@calim.ai, reply.christiano@gmail.com")
    by_email = {p.email: p for p in parsed}
    assert by_email["reply.christiano@gmail.com"].is_free_provider is True
    assert by_email["reply.christiano@gmail.com"].classification == "hr_or_generic"
    assert by_email["consultant@calim.ai"].is_free_provider is False


def test_clean_company_name_prevents_stealth_collision():
    e1 = parse_emails("jobs@alpha.ai")
    e2 = parse_emails("")
    c1 = clean_company_name("Stealth AI Startup", e1, row_number=10)
    c2 = clean_company_name("Stealth AI Startup", e2, row_number=25)
    c3 = clean_company_name("Stealth AI Startup", [], row_number=40)

    assert c1.is_anonymous is True
    assert c1.company_key == "anon-domain:alpha.ai"
    assert c2.company_key == "anon-row:25"
    assert c3.company_key == "anon-row:40"
    assert len({c1.company_key, c2.company_key, c3.company_key}) == 3


def test_clean_company_name_strips_domain_annotation():
    c = clean_company_name("PanScience (from email domain)", parse_emails("talent@panscience.xyz"), 12)
    assert c.display_name == "PanScience"
    assert c.name_origin == "inferred_from_email_domain"
    assert c.is_anonymous is False
    assert c.company_key == "name:panscience"


def test_parse_batches():
    assert parse_batches("2024/2025/2026/2027") == [2024, 2025, 2026, 2027]
    assert parse_batches("Not shown") == []


def test_parse_location_normalizes_cities_and_modes():
    locs1, mode1 = parse_location("Bangalore / Gurgaon (On-site)")
    assert locs1 == ["Bengaluru", "Gurugram"]
    assert mode1 == "onsite"

    locs2, mode2 = parse_location("Noida/Remote")
    assert locs2 == ["Noida", "Remote"]
    assert mode2 == "hybrid"

    locs3, mode3 = parse_location("Remote (India)")
    assert locs3 == ["Remote"]
    assert mode3 == "remote"


def test_parse_compensation_monthly_and_lpa():
    monthly = parse_compensation("₹25,000 – ₹40,000 / month")
    assert monthly.unit == "monthly_inr"
    assert monthly.min_amount == 25000
    assert monthly.max_amount == 40000

    lpa = parse_compensation("₹8 – ₹12 LPA")
    assert lpa.unit == "lpa_inr"
    assert lpa.min_amount == 800000
    assert lpa.max_amount == 1200000

    missing = parse_compensation("Not stated")
    assert missing.unit == "unspecified"
    assert missing.min_amount is None
