"""Password reset by email.

The link holds a token signed with a key that includes the current password hash,
so it works once, and never as a login.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

from jose import JWTError, jwt

from app.core import mailer
from app.core.config import get_settings
from app.models.core import User

logger = logging.getLogger("wishdeck.password_reset")

LINK_VALID_MINUTES = 60
SECONDS_BETWEEN_EMAILS = 2 * 60

_last_sent: dict[str, float] = {}

_TEXTS = {
    "en": (
        "Choose a new password for WishDeck",
        "Open this link to choose a new password for WishDeck. It works for one hour.\n\n"
        "{link}\n\n"
        "If you did not ask for this, you can ignore this email. Your password stays the same.",
    ),
    "sv": (
        "Välj ett nytt lösenord till WishDeck",
        "Öppna länken för att välja ett nytt lösenord till WishDeck. Den fungerar i en timme.\n\n"
        "{link}\n\n"
        "Om du inte har bett om detta kan du strunta i mejlet. Ditt lösenord ändras inte.",
    ),
}


def is_available(settings: dict[str, Any]) -> bool:
    """Needs a way to send email, and the site's own address for the link.

    The address must come from the settings: a request can claim any host.
    """
    host = urlsplit(settings["BASE_URL"] or "").hostname
    return mailer.is_configured(settings) and host not in (None, "localhost")


def _key(user: User) -> str:
    return f"{get_settings().SECRET_KEY}:password-reset:{user.hashed_password}"


def create_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=LINK_VALID_MINUTES)
    return jwt.encode({"sub": user.id, "exp": expires}, _key(user), algorithm="HS256")


def claimed_user_id(token: str) -> str | None:
    """Whose token it says it is. Not proof of anything until ``is_valid``."""
    try:
        return jwt.get_unverified_claims(token).get("sub")
    except JWTError:
        return None


def is_valid(token: str, user: User) -> bool:
    try:
        return jwt.decode(token, _key(user), algorithms=["HS256"]).get("sub") == user.id
    except JWTError:
        return False


def may_send(user_id: str) -> bool:
    """Keep others from filling somebody's inbox."""
    now = time.monotonic()
    if now - _last_sent.get(user_id, float("-inf")) < SECONDS_BETWEEN_EMAILS:
        return False
    _last_sent[user_id] = now
    return True


async def send_link(settings: dict[str, Any], email: str, token: str) -> None:
    subject, text = _TEXTS.get(settings["DEFAULT_LOCALE"], _TEXTS["en"])
    # After the #, the token does not reach server logs.
    link = f"{settings['BASE_URL'].rstrip('/')}/reset-password#{token}"
    try:
        await mailer.send(settings, [email], subject, text.format(link=link))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not send a password reset email: %s", type(exc).__name__)


__all__ = [
    "claimed_user_id",
    "create_token",
    "is_available",
    "is_valid",
    "may_send",
    "send_link",
]
