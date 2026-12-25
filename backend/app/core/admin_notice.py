"""Messages to the admins by ntfy, email and browser push.

``prepare`` reads what is needed from the database during the request. ``deliver``
does the slow sending afterwards, without holding on to the request's session.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Any

import httpx2
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import mailer, web_push
from app.core.config import resolve_settings
from app.core.settings_service import get_db_settings
from app.models.core import PushSubscription, User, UserRole

logger = logging.getLogger("wishdeck.admin_notice")

_TEXTS = {
    "en": {
        "title": "New account in WishDeck",
        "registered": "{name} created an account in WishDeck.",
        "someone": "Someone",
        "test_title": "Test from WishDeck",
        "test": "Notifications from WishDeck work.",
    },
    "sv": {
        "title": "Nytt konto i WishDeck",
        "registered": "{name} har skapat ett konto i WishDeck.",
        "someone": "Någon",
        "test_title": "Test från WishDeck",
        "test": "Aviseringar från WishDeck fungerar.",
    },
}


@dataclass
class Recipients:
    """Plain data, so that it can be used after the request has ended."""

    settings: dict[str, Any]
    emails: list[str]
    subscriptions: list[web_push.Subscription]
    push_key: str | None
    session_factory: async_sessionmaker[AsyncSession]


@dataclass
class Notice:
    title: str
    text: str
    # Only for email, which goes straight to the admins' own addresses.
    email_text: str
    # Also sent by email when only password resets use email.
    is_test: bool = False


def _texts(recipients: Recipients) -> dict[str, str]:
    return _TEXTS.get(recipients.settings["DEFAULT_LOCALE"], _TEXTS["en"])


def registration_notice(recipients: Recipients, name: str | None, email: str) -> Notice:
    texts = _texts(recipients)
    name = " ".join((name or "").split())[:100]
    email_text = texts["registered"].format(name=f"{name} ({email})" if name else email)
    base_url = recipients.settings["BASE_URL"] or ""
    if base_url.startswith("https://"):
        email_text += f"\n\n{base_url.rstrip('/')}/users"
    return Notice(
        title=texts["title"],
        text=texts["registered"].format(name=name or texts["someone"]),
        email_text=email_text,
    )


def test_notice(recipients: Recipients) -> Notice:
    texts = _texts(recipients)
    return Notice(
        title=texts["test_title"], text=texts["test"], email_text=texts["test"], is_test=True
    )


async def prepare(session: AsyncSession, only: User | None = None) -> Recipients:
    """Collect every active admin's addresses, or only those of one admin."""
    db_settings = await get_db_settings(session)
    admins = select(User.id).where(User.role == UserRole.ADMIN, User.is_active.is_(True))
    if only:
        admins = admins.where(User.id == only.id)
    subscriptions = await session.scalars(
        select(PushSubscription).where(PushSubscription.user_id.in_(admins))
    )
    return Recipients(
        settings={s["key"]: s["value"] for s in resolve_settings(db_settings)},
        emails=list(await session.scalars(select(User.email).where(User.id.in_(admins)))),
        subscriptions=[
            web_push.Subscription(endpoint=s.endpoint, p256dh=s.p256dh, auth=s.auth)
            for s in subscriptions
        ],
        push_key=db_settings.get(web_push.KEY_SETTING),
        session_factory=async_sessionmaker(session.bind),
    )


async def _send_ntfy(url: str, notice: Notice) -> None:
    async with httpx2.AsyncClient(timeout=10) as http_client:
        response = await http_client.post(url.strip(), content=notice.text.encode())
        response.raise_for_status()


async def _send_push(recipients: Recipients, notice: Notice) -> None:
    settings = recipients.settings
    payload = json.dumps({"title": notice.title, "body": notice.text, "url": "/users"}).encode()
    async with httpx2.AsyncClient(timeout=10) as http_client:
        results = await asyncio.gather(
            *(
                web_push.send(http_client, s, payload, recipients.push_key, settings["BASE_URL"])
                for s in recipients.subscriptions
            ),
            return_exceptions=True,
        )
    gone = [
        s.endpoint
        for s, result in zip(recipients.subscriptions, results)
        if isinstance(result, web_push.SubscriptionGone)
    ]
    if gone:
        async with recipients.session_factory() as session:
            await session.execute(
                delete(PushSubscription).where(PushSubscription.endpoint.in_(gone))
            )
            await session.commit()
    errors = [r for r in results if isinstance(r, Exception)]
    failed = [e for e in errors if not isinstance(e, web_push.SubscriptionGone)]
    if failed or len(errors) == len(results):
        raise (failed or errors)[0]


async def _attempt(channel: str, sending: Awaitable[None]) -> str | None:
    """Return why it failed, or None. A failure must never affect the sign-up."""
    try:
        await sending
    except Exception as exc:  # noqa: BLE001
        # The addresses work like passwords, and the error text can contain them.
        logger.warning("Could not notify the admins by %s: %s", channel, type(exc).__name__)
        return (str(exc) or type(exc).__name__)[:300]
    return None


async def deliver(recipients: Recipients, notice: Notice) -> dict[str, str | None]:
    """Send through every channel that is set up. Returns {channel: error or None}."""
    settings = recipients.settings
    channels: dict[str, Awaitable[None]] = {}
    if settings["REGISTRATION_NOTIFY_URL"]:
        channels["ntfy"] = _send_ntfy(settings["REGISTRATION_NOTIFY_URL"], notice)
    if mailer.is_configured(settings) and recipients.emails:
        if notice.is_test or settings["NOTIFY_ADMINS_BY_EMAIL"]:
            channels["email"] = mailer.send(
                settings, recipients.emails, notice.title, notice.email_text
            )
    if recipients.push_key and recipients.subscriptions:
        channels["push"] = _send_push(recipients, notice)
    results = await asyncio.gather(*(_attempt(c, sending) for c, sending in channels.items()))
    return dict(zip(channels, results))


__all__ = ["Notice", "Recipients", "deliver", "prepare", "registration_notice", "test_notice"]
