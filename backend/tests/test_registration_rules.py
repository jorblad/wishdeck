"""Who can create an account: with a password and through SSO."""
from __future__ import annotations

import httpx2
import pytest

from conftest import register_and_login

ISSUER = "https://sso.example.com"


@pytest.fixture
def sso(monkeypatch):
    """An SSO provider. Set ``sso["email"]`` to choose who signs in."""
    person = {"email": "new@example.com"}

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("openid-configuration"):
            return httpx2.Response(200, json={
                "token_endpoint": f"{ISSUER}/token", "userinfo_endpoint": f"{ISSUER}/userinfo",
            })
        if request.url.path == "/token":
            return httpx2.Response(200, json={"access_token": "x"})
        return httpx2.Response(200, json={"sub": person["email"], **person})

    class Client(httpx2.AsyncClient):
        def __init__(self, **kwargs):
            super().__init__(transport=httpx2.MockTransport(answer), **kwargs)

    monkeypatch.setattr(httpx2, "AsyncClient", Client)
    monkeypatch.setenv("OIDC_ENABLED", "true")
    monkeypatch.setenv("OIDC_ISSUER_URL", ISSUER)
    monkeypatch.setenv("OIDC_CLIENT_ID", "wishdeck")
    return person


async def _sso_login(client):
    return await client.post("/api/v1/auth/oidc/callback", json={"code": "c"})


async def _set(client, **values):
    r = await client.put("/api/v1/settings", json={"values": values})
    assert r.status_code == 200


async def _emails(client):
    return {u["email"] for u in (await client.get("/api/v1/auth/users")).json()}


async def test_registration_off_stops_passwords_but_not_sso(client, sso):
    await register_and_login(client)
    await _set(client, ENABLE_REGISTRATION=False)
    assert (await client.get("/api/v1/settings/public")).json()["ENABLE_REGISTRATION"] is False

    r = await client.post(
        "/api/v1/auth/register", json={"email": "x@example.com", "password": "S3cret!!"}
    )
    assert (r.status_code, r.json()["detail"]) == (403, "Registration disabled")
    assert await _emails(client) == {"owner@example.com"}
    assert (await _sso_login(client)).status_code == 200
    assert (await client.get("/api/v1/auth/me")).json()["email"] == "new@example.com"


async def test_only_allowed_email_domains(client, sso):
    await register_and_login(client)
    await _set(client, ALLOWED_EMAIL_DOMAINS=" Family.example, @other.example ")

    async def register(email):
        return await client.post(
            "/api/v1/auth/register", json={"email": email, "password": "S3cret!!"}
        )

    assert (await register("a@FAMILY.example ")).status_code == 201
    assert (await register("b@other.example")).status_code == 201
    for email in ("c@example.com", "c@sub.family.example", "c@family.example@example.com"):
        r = await register(email)
        assert (r.status_code, r.json()["detail"]) == (403, "Email domain not allowed")
    assert (await _sso_login(client)).status_code == 200  # the provider decides who gets in


async def test_sso_account_creation_can_be_turned_off_alone(client, sso):
    await register_and_login(client)
    await _set(client, OIDC_AUTO_CREATE_USERS=False)
    assert (await _sso_login(client)).status_code == 403
    r = await client.post(
        "/api/v1/auth/register", json={"email": "x@example.com", "password": "S3cret!!"}
    )
    assert r.status_code == 201


@pytest.mark.parametrize("setting, role", [(None, "user"), ("admin", "admin"), ("boss", "user")])
async def test_role_of_new_sso_accounts(client, sso, monkeypatch, setting, role):
    if setting:
        monkeypatch.setenv("OIDC_DEFAULT_ROLE", setting)
    assert (await _sso_login(client)).status_code == 200
    assert (await client.get("/api/v1/auth/me")).json()["role"] == role


async def test_disabled_account_cannot_sign_in_with_sso(client, sso):
    await register_and_login(client)
    user = (await client.post(
        "/api/v1/auth/users", json={"email": "new@example.com", "password": "S3cret!!"}
    )).json()
    await client.put(f"/api/v1/auth/users/{user['id']}", json={"is_active": False})
    r = await _sso_login(client)
    assert (r.status_code, r.json()["detail"]) == (403, "Account disabled")


@pytest.mark.parametrize("verified, status", [(None, 200), (True, 200), (False, 403), ("false", 403)])
async def test_sso_joins_an_existing_account_only_with_a_confirmed_email(
    client, sso, verified, status
):
    await register_and_login(client, email="new@example.com")
    client.cookies.clear()
    if verified is not None:
        sso["email_verified"] = verified
    assert (await _sso_login(client)).status_code == status
    assert (await client.get("/api/v1/auth/me")).status_code == (200 if status == 200 else 401)


async def test_sso_without_a_user_id_is_refused(client, sso):
    sso["sub"] = None
    assert (await _sso_login(client)).status_code == 400


@pytest.mark.parametrize("setting, expected", [("unlisted", "unlisted"), ("nonsense", "private")])
async def test_default_visibility_of_new_wishlists(client, monkeypatch, setting, expected):
    await register_and_login(client)
    monkeypatch.setenv("DEFAULT_VISIBILITY", setting)
    r = await client.post("/api/v1/wishlists", json={"title": "A"})
    assert r.json()["visibility"] == expected
    r = await client.post("/api/v1/wishlists", json={"title": "B", "visibility": "public"})
    assert r.json()["visibility"] == "public"
