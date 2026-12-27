"""Example values for SECRET_KEY are public, so logins must not be signed with them."""
from pathlib import Path

import pytest

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, decode_token
from app.core.signing_key import EXAMPLE_KEYS, KEY_SETTING, ensure_own_signing_key
from conftest import register_and_login

ROOT = Path(__file__).resolve().parents[2]


async def test_an_example_key_is_replaced_once(session_factory, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SECRET_KEY", "change-me-please")
    forged = create_access_token("someone")

    async with session_factory() as session:
        await ensure_own_signing_key(session)
    first = settings.SECRET_KEY
    assert first not in EXAMPLE_KEYS
    with pytest.raises(Exception, match="Signature"):
        decode_token(forged)

    # After a restart the same key is used, so nobody is logged out.
    settings.SECRET_KEY = "change-me-please"
    async with session_factory() as session:
        await ensure_own_signing_key(session)
    assert settings.SECRET_KEY == first


async def test_a_key_of_your_own_is_kept(session_factory, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SECRET_KEY", "my-own-long-and-random-key")
    async with session_factory() as session:
        await ensure_own_signing_key(session)
    assert settings.SECRET_KEY == "my-own-long-and-random-key"


async def test_the_generated_key_is_not_shown(client, session_factory, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SECRET_KEY", "change-me-please")
    async with session_factory() as session:
        await ensure_own_signing_key(session)
    await register_and_login(client)
    for path in ("/api/v1/settings", "/api/v1/settings/public"):
        text = (await client.get(path)).text
        assert KEY_SETTING not in text and settings.SECRET_KEY not in text


def test_all_examples_in_the_repository_are_known():
    assert Settings.model_fields["SECRET_KEY"].default in EXAMPLE_KEYS
    env = (ROOT / ".env.example").read_text()
    assert env.split("SECRET_KEY=")[1].splitlines()[0] in EXAMPLE_KEYS
    compose = (ROOT / "docker-compose.yml").read_text()
    assert compose.split("${SECRET_KEY:-")[1].split("}")[0] in EXAMPLE_KEYS
