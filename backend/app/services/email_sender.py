"""Strict test-only SMTP sender (locked to the authenticated user's own email address)."""

from __future__ import annotations

import asyncio
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal

from app.core.config import Settings


class SelfRecipientGuardError(PermissionError):
    """Raised whenever a request attempts to send to any address other than the user's own email."""


@dataclass(frozen=True)
class TestSendOutcome:
    delivered_to_email: str
    delivery_mode: Literal["smtp_sent", "simulated_no_smtp"]
    smtp_configured: bool
    message: str


def _send_smtp_sync(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
) -> None:
    msg = EmailMessage()
    msg["From"] = from_email or username
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
            server.login(username, password)
            server.send_message(msg, from_addr=msg["From"], to_addrs=[to_email])
    else:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(username, password)
            server.send_message(msg, from_addr=msg["From"], to_addrs=[to_email])


async def send_test_email_to_self(
    *,
    authenticated_user_email: str,
    requested_target_email: str | None,
    intended_company: str,
    intended_role: str,
    intended_contact_email: str,
    subject: str,
    body: str,
    settings: Settings,
) -> TestSendOutcome:
    """Deliver a test email strictly to authenticated_user_email (never external contacts)."""
    user_email = authenticated_user_email.lower().strip()
    if requested_target_email is not None:
        req = requested_target_email.lower().strip()
        if req != user_email:
            raise SelfRecipientGuardError(
                "Assignment safety lock: test emails may only be sent to your own registered email address."
            )

    test_subject = f"[StartupReach Test] {subject}"
    test_body = (
        "--- STARTUPREACH AI TEST SEND (DELIVERED TO YOUR OWN EMAIL ONLY) ---\n"
        f"Intended Company: {intended_company}\n"
        f"Intended Role: {intended_role}\n"
        f"Intended Contact (NOT emailed): {intended_contact_email}\n"
        "---------------------------------------------------------------------\n\n"
        f"{body}"
    )

    smtp_configured = bool(settings.smtp_username.strip() and settings.smtp_password.strip())
    if not smtp_configured:
        return TestSendOutcome(
            delivered_to_email=user_email,
            delivery_mode="simulated_no_smtp",
            smtp_configured=False,
            message=(
                f"Simulated test send logged for {user_email}. "
                "Configure SMTP_USERNAME and SMTP_PASSWORD in .env for live inbox delivery."
            ),
        )

    await asyncio.to_thread(
        _send_smtp_sync,
        host=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username.strip(),
        password=settings.smtp_password.strip(),
        from_email=settings.smtp_from_email.strip() or settings.smtp_username.strip(),
        to_email=user_email,
        subject=test_subject,
        body=test_body,
    )

    return TestSendOutcome(
        delivered_to_email=user_email,
        delivery_mode="smtp_sent",
        smtp_configured=True,
        message=f"Test email sent via SMTP to your registered email ({user_email}).",
    )
