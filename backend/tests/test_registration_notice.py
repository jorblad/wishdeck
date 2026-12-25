"""Admins are told when somebody creates an account."""
from __future__ import annotations

import pytest
from sqlalchemy import select

from app.api.v1 import auth
from app.core import registration_notice
from app.models.core import User
from conftest import register_and_login

TOPIC = "https://ntfy.example.com/secret-topic"


async def _register(client, email, name=None):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "S3cret!!", "full_name": name},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def _new_count(client):
    return (await client.get("/api/v1/auth/users/new")).json()["count"]


@pytest.fixture
def notices(monkeypatch):
    sent = []

    async def _record(url, name, locale):
        sent.append((url, name, locale))

    monkeypatch.setattr(auth, "send_registration_notice", _record)
    return sent


async def test_new_accounts_are_counted_until_seen(client):
    await register_and_login(client)
    assert await _new_count(client) == 0  # not the admin's own account

    anna = await _register(client, "anna@example.com")
    bo = await _register(client, "bo@example.com")
    await client.post(
        "/api/v1/auth/users", json={"email": "made@example.com", "password": "S3cret!!"}
    )
    assert await _new_count(client) == 2  # not the one the admin created

    listed = (await client.get("/api/v1/auth/users")).json()
    assert {u["id"] for u in listed if u["is_new"]} == {anna, bo}

    seen = await client.post("/api/v1/auth/users/seen", json={"user_ids": [anna]})
    assert seen.status_code == 204
    assert await _new_count(client) == 1


async def test_only_admins_see_new_accounts(client):
    await register_and_login(client)
    await register_and_login(client, "member@example.com")  # now signed in as a member
    assert (await client.get("/api/v1/auth/users/new")).status_code == 403
    seen = await client.post("/api/v1/auth/users/seen", json={"user_ids": []})
    assert seen.status_code == 403


async def test_push_is_sent_only_when_configured(client, notices):
    await register_and_login(client)
    await _register(client, "anna@example.com", "Anna")
    assert notices == []

    await client.put(
        "/api/v1/settings",
        json={"values": {"REGISTRATION_NOTIFY_URL": TOPIC, "DEFAULT_LOCALE": "sv"}},
    )
    await _register(client, "bo@example.com", "Bo")
    assert notices == [(TOPIC, "Bo", "sv")]

    # The address works like a password: members must not see it.
    await client.post(
        "/api/v1/auth/login", json={"username": "bo@example.com", "password": "S3cret!!"}
    )
    settings = (await client.get("/api/v1/settings")).json()["settings"]
    value = next(s["value"] for s in settings if s["key"] == "REGISTRATION_NOTIFY_URL")
    assert value != TOPIC
    assert "REGISTRATION_NOTIFY_URL" not in (await client.get("/api/v1/settings/public")).json()


async def test_unreachable_push_address_does_not_stop_sign_up(client, caplog):
    await register_and_login(client)
    await client.put(
        "/api/v1/settings",
        json={"values": {"REGISTRATION_NOTIFY_URL": "http://127.0.0.1:1/secret-topic"}},
    )
    await _register(client, "anna@example.com")
    assert "Could not send the registration notice" in caplog.text
    assert "secret-topic" not in "".join(
        r.getMessage() for r in caplog.records if r.name == registration_notice.logger.name
    )


async def test_account_is_saved_before_the_push_is_sent(client, session_factory, monkeypatch):
    """A slow push must not keep the new person from logging in."""
    await register_and_login(client)
    await client.put("/api/v1/settings", json={"values": {"REGISTRATION_NOTIFY_URL": TOPIC}})
    saved = []

    async def _look_up(url, name, locale):
        async with session_factory() as session:
            saved.extend(await session.scalars(select(User.email).where(User.full_name == name)))

    monkeypatch.setattr(auth, "send_registration_notice", _look_up)
    await _register(client, "anna@example.com", "Anna")
    assert saved == ["anna@example.com"]
