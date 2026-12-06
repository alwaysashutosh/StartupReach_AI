"""Passive DNS MX lookup helper for Admin contact domain checks (never sends emails)."""

from __future__ import annotations

import asyncio
import dns.exception
import dns.resolver


def _lookup_mx_sync(domain: str, timeout_seconds: float = 3.0) -> list[str]:
    resolver = dns.resolver.Resolver()
    resolver.lifetime = timeout_seconds
    resolver.timeout = timeout_seconds
    try:
        answers = resolver.resolve(domain, "MX")
        hosts = sorted((r.preference, str(r.exchange).rstrip(".")) for r in answers)
        return [host for _, host in hosts if host]
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.Timeout):
        return []
    except Exception:
        return []


async def check_domain_mx(domain: str) -> list[str]:
    """Run passive DNS MX lookup without blocking the async event loop."""
    clean_domain = (domain or "").strip().lower()
    if not clean_domain or "." not in clean_domain:
        return []
    return await asyncio.to_thread(_lookup_mx_sync, clean_domain)
