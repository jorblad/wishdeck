"""Browser push messages (RFC 8030, encrypted per RFC 8291, signed per RFC 8292)."""
from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import http_ece
import httpx2
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import SystemSetting

# Kept with the settings but not listed among them, so no API returns it.
KEY_SETTING = "WEB_PUSH_PRIVATE_KEY"

# Push services want to know whom to contact about the sender.
_FALLBACK_CONTACT = "https://github.com/jorblad/wishdeck"


@dataclass
class Subscription:
    endpoint: str
    p256dh: str
    auth: str


class SubscriptionGone(Exception):
    """The browser has dropped the subscription, so it can be deleted."""


def b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def public_key(private_pem: str) -> str:
    key = serialization.load_pem_private_key(private_pem.encode(), password=None)
    return _b64encode(
        key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    )


async def ensure_private_key(session: AsyncSession) -> str:
    """Return this installation's signing key, and create it the first time."""
    row = await session.scalar(select(SystemSetting).where(SystemSetting.key == KEY_SETTING))
    if row and row.value:
        return row.value
    pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    session.add(SystemSetting(key=KEY_SETTING, value=pem, value_type="str"))
    await session.flush()
    return pem


async def send(
    http_client: httpx2.AsyncClient,
    subscription: Subscription,
    payload: bytes,
    private_pem: str,
    base_url: str | None,
) -> None:
    target = urlsplit(subscription.endpoint)
    token = jwt.encode(
        {
            "aud": f"{target.scheme}://{target.netloc}",
            "exp": int(time.time()) + 12 * 60 * 60,
            "sub": base_url if (base_url or "").startswith("https://") else _FALLBACK_CONTACT,
        },
        private_pem,
        algorithm="ES256",
    )
    body = http_ece.encrypt(
        payload,
        salt=os.urandom(16),
        private_key=ec.generate_private_key(ec.SECP256R1()),
        dh=b64decode(subscription.p256dh),
        auth_secret=b64decode(subscription.auth),
        version="aes128gcm",
    )
    response = await http_client.post(
        subscription.endpoint,
        content=body,
        headers={
            "Authorization": f"vapid t={token}, k={public_key(private_pem)}",
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": str(24 * 60 * 60),
        },
    )
    if response.status_code in (404, 410):
        raise SubscriptionGone("The browser no longer accepts notifications")
    response.raise_for_status()


__all__ = [
    "KEY_SETTING",
    "Subscription",
    "SubscriptionGone",
    "b64decode",
    "ensure_private_key",
    "public_key",
    "send",
]
