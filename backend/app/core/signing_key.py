"""A signing key of its own for installations that never set SECRET_KEY.

Logins are signed with SECRET_KEY. The example values are public, so they must
never be used for that.
"""
from __future__ import annotations

import logging
import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.core import SystemSetting

logger = logging.getLogger("wishdeck.signing_key")

# Kept with the settings but not listed among them, so no API returns it.
KEY_SETTING = "GENERATED_SECRET_KEY"

# From config.py, docker-compose.yml and .env.example.
EXAMPLE_KEYS = {
    "",
    "change-me-in-production-please-use-a-long-random-string",
    "change-me-please",
    "generate-a-long-random-string-here",
}


async def ensure_own_signing_key(session: AsyncSession) -> None:
    """Replace an example key with one that is generated once and then kept."""
    settings = get_settings()
    if settings.SECRET_KEY.strip() not in EXAMPLE_KEYS:
        return
    key = await session.scalar(
        select(SystemSetting.value).where(SystemSetting.key == KEY_SETTING)
    )
    if not key:
        key = secrets.token_urlsafe(48)
        session.add(SystemSetting(key=KEY_SETTING, value=key, value_type="str"))
        await session.commit()
    settings.SECRET_KEY = key
    logger.warning("SECRET_KEY is not set. Using a generated key from the database.")


__all__ = ["EXAMPLE_KEYS", "KEY_SETTING", "ensure_own_signing_key"]
