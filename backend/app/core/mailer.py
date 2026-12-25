"""Email through Resend or an SMTP server, whichever is set up."""
from __future__ import annotations

import asyncio
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

import httpx2

# Works without a domain, but only reaches the owner of the Resend account.
_RESEND_TEST_SENDER = "WishDeck <onboarding@resend.dev>"


def is_configured(settings: dict[str, Any]) -> bool:
    return bool(settings["RESEND_API_KEY"] or settings["SMTP_HOST"])


async def send(settings: dict[str, Any], to: list[str], subject: str, text: str) -> None:
    """Send to each address separately, so that nobody sees the others' addresses."""
    if settings["RESEND_API_KEY"]:
        await _send_resend(settings, to, subject, text)
    else:
        await asyncio.to_thread(_send_smtp, settings, to, subject, text)


async def _send_resend(settings: dict[str, Any], to: list[str], subject: str, text: str) -> None:
    errors = []
    async with httpx2.AsyncClient(timeout=10) as http_client:
        for address in to:
            response = await http_client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings['RESEND_API_KEY'].strip()}"},
                json={
                    "from": settings["EMAIL_FROM"] or _RESEND_TEST_SENDER,
                    "to": [address],
                    "subject": subject,
                    "text": text,
                },
            )
            if response.is_error:
                errors.append(_resend_error(response))
    if errors:
        raise RuntimeError(errors[0])


def _resend_error(response: httpx2.Response) -> str:
    """Resend explains what to change, such as verifying the domain."""
    try:
        return str(response.json()["message"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"


def _send_smtp(settings: dict[str, Any], to: list[str], subject: str, text: str) -> None:
    host = settings["SMTP_HOST"].strip()
    port = settings["SMTP_PORT"]
    security = settings["SMTP_SECURITY"]
    username = settings["SMTP_USERNAME"]
    context = ssl.create_default_context()
    if security == "tls":
        smtp = smtplib.SMTP_SSL(host, port, timeout=15, context=context)
    else:
        smtp = smtplib.SMTP(host, port, timeout=15)
    with smtp:
        if security == "starttls":
            smtp.starttls(context=context)
        if username:
            smtp.login(username, settings["SMTP_PASSWORD"] or "")
        for address in to:
            message = EmailMessage()
            message["Subject"] = subject
            message["From"] = settings["EMAIL_FROM"] or username
            message["To"] = address
            message.set_content(text)
            smtp.send_message(message)


__all__ = ["is_configured", "send"]
