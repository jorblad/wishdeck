"""Choosing a new password with a link sent by email."""
from __future__ import annotations

import pytest

from app.core import mailer, password_reset
from conftest import register_and_login

API = "/api/v1/auth"


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    async def _record(settings, to, subject, text):
        sent.append((to, subject, text))

    monkeypatch.setattr(mailer, "send", _record)
    monkeypatch.setattr(password_reset, "_last_sent", {})
    return sent


async def _set_up(client, **values):
    await register_and_login(client)
    values = {
        "RESEND_API_KEY": "re_123",
        "BASE_URL": "https://wish.example.com",
        "NOTIFY_ADMINS_BY_EMAIL": False,
        **values,
    }
    await client.put("/api/v1/settings", json={"values": values})
    await client.post(
        f"{API}/register", json={"email": "anna@example.com", "password": "0ld-secret"}
    )
    client.cookies.clear()


async def _ask(client, email="anna@example.com"):
    resp = await client.post(f"{API}/password-reset/request", json={"email": email})
    assert resp.status_code == 204


async def _confirm(client, token, password="N3w-secret"):
    return await client.post(
        f"{API}/password-reset/confirm", json={"token": token, "new_password": password}
    )


async def _login(client, password):
    resp = await client.post(
        f"{API}/login", json={"username": "anna@example.com", "password": password}
    )
    return resp.status_code


def _token(outbox):
    link = next(w for w in outbox[-1][2].split() if w.startswith("https://"))
    address, token = link.split("#")
    assert address == "https://wish.example.com/reset-password"
    return token


async def test_reset_link_works_once(client, outbox):
    await _set_up(client)
    await _ask(client, " Anna@Example.com ")
    assert [to for to, _, _ in outbox] == [["anna@example.com"]]
    token = _token(outbox)

    # The link is not a login.
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.get(f"{API}/me", headers=headers)).status_code == 401

    assert (await _confirm(client, token, "short")).status_code == 422
    assert (await _confirm(client, token)).status_code == 204
    assert await _login(client, "0ld-secret") == 401
    assert await _login(client, "N3w-secret") == 200
    assert (await _confirm(client, token, "An0ther-one")).status_code == 400


async def test_reset_lifts_the_pause_after_failed_logins(client, outbox):
    await _set_up(client)
    for _ in range(10):
        await _login(client, "guess")
    assert await _login(client, "0ld-secret") == 429
    await _ask(client)
    await _confirm(client, _token(outbox))
    assert await _login(client, "N3w-secret") == 200


async def test_unknown_email_gets_the_same_answer(client, outbox):
    await _set_up(client)
    await _ask(client, "nobody@example.com")
    assert outbox == []


async def test_emails_are_not_repeated_right_away(client, outbox):
    await _set_up(client)
    await _ask(client)
    await _ask(client)
    assert len(outbox) == 1


async def test_disabled_account_cannot_reset(client, outbox):
    await _set_up(client)
    await _ask(client)
    token = _token(outbox)
    await client.post(
        f"{API}/login", json={"username": "owner@example.com", "password": "S3cret!!"}
    )
    users = (await client.get(f"{API}/users")).json()
    anna = next(u["id"] for u in users if u["email"] == "anna@example.com")
    await client.put(f"{API}/users/{anna}", json={"is_active": False})
    assert (await _confirm(client, token)).status_code == 400


async def test_expired_and_forged_links_are_refused(client, outbox, monkeypatch):
    await _set_up(client)
    monkeypatch.setattr(password_reset, "LINK_VALID_MINUTES", -1)
    await _ask(client)
    for token in (_token(outbox), "nonsense", ""):
        assert (await _confirm(client, token)).status_code == 400


@pytest.mark.parametrize(
    "values", [{"RESEND_API_KEY": ""}, {"BASE_URL": "http://localhost:8000"}]
)
async def test_reset_needs_email_and_the_sites_address(client, outbox, values):
    await _set_up(client, **values)
    public = (await client.get("/api/v1/settings/public")).json()
    assert public["PASSWORD_RESET_AVAILABLE"] is False
    await _ask(client)
    assert outbox == []


async def test_login_page_can_tell_that_reset_is_available(client, outbox):
    await _set_up(client)
    public = (await client.get("/api/v1/settings/public")).json()
    assert public["PASSWORD_RESET_AVAILABLE"] is True
    assert "RESEND_API_KEY" not in public
