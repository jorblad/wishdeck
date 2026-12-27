"""Which logins stop working, and when."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.core import security
from app.core.security import create_access_token
from conftest import register_and_login


@pytest.fixture
def login_from_yesterday(monkeypatch):
    """A login made a while ago, for example on a lost phone."""

    def _make(user_id):
        class Earlier(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(timezone.utc) - timedelta(hours=1)

        with monkeypatch.context() as patch:
            patch.setattr(security, "datetime", Earlier)
            return create_access_token(user_id)

    return _make


async def _status_with(client, token):
    headers = {"Authorization": f"Bearer {token}"}
    return (await client.get("/api/v1/auth/me", headers=headers)).status_code


async def test_changing_the_password_ends_other_logins(client, login_from_yesterday):
    await register_and_login(client)
    me = (await client.get("/api/v1/auth/me")).json()
    old = login_from_yesterday(me["id"])
    assert await _status_with(client, old) == 200

    changed = await client.put(
        "/api/v1/auth/me/password",
        json={"current_password": "S3cret!!", "new_password": "N3wsecret!"},
    )
    assert changed.status_code == 204
    assert await _status_with(client, old) == 401
    # The device in use stays logged in.
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_a_new_password_from_the_admin_ends_logins(client, login_from_yesterday):
    await register_and_login(client)
    admin = (await client.get("/api/v1/auth/me")).json()
    member = (await client.post(
        "/api/v1/auth/users", json={"email": "m@example.com", "password": "S3cret!!"}
    )).json()
    for user in (member, admin):
        old = login_from_yesterday(user["id"])
        assert await _status_with(client, old) == 200
        resp = await client.put(
            f"/api/v1/auth/users/{user['id']}", json={"password": "N3wsecret!"}
        )
        assert resp.status_code == 200
        assert await _status_with(client, old) == 401
        assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_a_disabled_account_counts_as_a_visitor(client):
    await register_and_login(client)
    wl = (await client.post("/api/v1/wishlists", json={"title": "Secret"})).json()
    member = (await client.post(
        "/api/v1/auth/users", json={"email": "m@example.com", "password": "S3cret!!"}
    )).json()
    await client.post(f"/api/v1/wishlists/{wl['id']}/shares", json={"user_id": member["id"]})
    link = f"/api/v1/wishlists/public/{wl['slug']}"
    admin = client.cookies.get("access_token")

    client.cookies.set("access_token", create_access_token(member["id"]))
    assert (await client.get(link)).status_code == 200
    client.cookies.clear()
    client.cookies.set("access_token", admin)
    await client.put(f"/api/v1/auth/users/{member['id']}", json={"is_active": False})
    client.cookies.clear()
    client.cookies.set("access_token", create_access_token(member["id"]))
    assert (await client.get(link)).status_code == 403
