"""Push message to the admin when somebody creates an account."""
from __future__ import annotations

import logging

import httpx2

logger = logging.getLogger("wishdeck.registration_notice")

_MESSAGES = {
    "en": ("{name} created an account in WishDeck.", "Someone"),
    "sv": ("{name} har skapat ett konto i WishDeck.", "Någon"),
}


async def send_registration_notice(url: str, name: str | None, locale: str | None) -> None:
    """Post the message to an ntfy topic. A failure must never affect the sign-up."""
    text, someone = _MESSAGES.get(locale or "en", _MESSAGES["en"])
    message = text.format(name=(name or "").strip()[:100] or someone)
    try:
        async with httpx2.AsyncClient(timeout=10) as http_client:
            response = await http_client.post(url.strip(), content=message.encode())
            response.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        # The address works like a password, and the error text can contain it.
        logger.warning("Could not send the registration notice: %s", type(exc).__name__)


__all__ = ["send_registration_notice"]
