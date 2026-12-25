from __future__ import annotations


async def test_register_first_user_becomes_admin(client):
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "admin@example.com", "password": "S3cret!!", "full_name": "Admin"},
    )
    assert r.status_code == 201
    assert r.json()["role"] == "admin"


async def test_register_then_login_sets_cookie(client):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "u@example.com", "password": "S3cret!!"},
    )
    r = await client.post("/api/v1/auth/login", json={"username": "u@example.com", "password": "S3cret!!"})
    assert r.status_code == 200
    assert "access_token" in r.cookies

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "u@example.com"


async def test_login_wrong_password_rejected(client):
    await client.post("/api/v1/auth/register", json={"email": "u2@example.com", "password": "S3cret!!"})
    r = await client.post("/api/v1/auth/login", json={"username": "u2@example.com", "password": "wrong"})
    assert r.status_code == 401


async def test_registration_disabled_via_env(client, monkeypatch):
    monkeypatch.setenv("ENABLE_REGISTRATION", "false")
    r = await client.post(
        "/api/v1/auth/register", json={"email": "x@example.com", "password": "S3cret!!"}
    )
    assert r.status_code == 403


async def _register(client, email, **extra):
    return await client.post(
        "/api/v1/auth/register", json={"email": email, "password": "S3cret!!", **extra}
    )


async def _login(client, email, password="S3cret!!"):
    return await client.post(
        "/api/v1/auth/login", json={"username": email, "password": password}
    )


async def test_same_local_part_gets_its_own_username(client):
    first = await _register(client, "anna@example.com")
    second = await _register(client, "anna@example.org")
    assert first.json()["username"] == "anna"
    assert second.status_code == 201, second.text
    assert second.json()["username"] == "anna2"

    # A username somebody typed is never changed behind their back.
    taken = await _register(client, "other@example.com", username="anna")
    assert taken.status_code == 409
    assert taken.json()["detail"] == "Username already in use"


async def test_email_is_case_insensitive(client):
    r = await _register(client, " Anna@Example.com ")
    assert r.json()["email"] == "anna@example.com"
    assert (await _login(client, "ANNA@example.com")).status_code == 200
    assert (await _register(client, "ANNA@EXAMPLE.COM")).status_code == 409


async def test_login_with_email_stored_before_normalization(client, session_factory):
    from app.core.security import hash_password
    from app.models.core import User

    async with session_factory() as session:
        for email, password in (("Old@example.com", "first-pw"), ("old@example.com", "second-pw")):
            session.add(User(email=email, hashed_password=hash_password(password)))
        await session.commit()

    # Two accounts that differ only by case both stay reachable.
    assert (await _login(client, "Old@example.com", "first-pw")).status_code == 200
    assert (await _login(client, "old@example.com", "second-pw")).status_code == 200


async def test_registration_rejects_short_password_and_bad_email(client):
    short = await client.post(
        "/api/v1/auth/register", json={"email": "a@example.com", "password": "short"}
    )
    assert short.status_code == 422
    assert (await _register(client, "not-an-email")).status_code == 422


async def test_change_own_password(client):
    await _register(client, "me@example.com")
    url = "/api/v1/auth/me/password"
    body = {"current_password": "S3cret!!", "new_password": "N3w-secret"}
    assert (await client.put(url, json=body)).status_code == 401
    await _login(client, "me@example.com")

    wrong = await client.put(url, json={**body, "current_password": "nope"})
    assert wrong.status_code == 403
    assert (await client.put(url, json={**body, "new_password": "short"})).status_code == 422
    assert (await client.put(url, json=body)).status_code == 204

    assert (await _login(client, "me@example.com")).status_code == 401
    assert (await _login(client, "me@example.com", "N3w-secret")).status_code == 200


async def test_password_guessing_is_paused(client, monkeypatch):
    from app.core import login_throttle

    now = 1000.0
    monkeypatch.setattr(login_throttle, "_failures", {})
    monkeypatch.setattr(login_throttle.time, "monotonic", lambda: now)
    await _register(client, "target@example.com")
    await _register(client, "bystander@example.com")

    for _ in range(login_throttle.MAX_FAILURES):
        assert (await _login(client, "target@example.com", "guess")).status_code == 401
    # Changing the case must not get around it, nor does the right password.
    assert (await _login(client, "TARGET@example.com", "guess")).status_code == 429
    assert (await _login(client, "target@example.com")).status_code == 429
    assert (await _login(client, "bystander@example.com")).status_code == 200

    now += login_throttle.WINDOW_SECONDS + 1
    assert (await _login(client, "target@example.com")).status_code == 200


async def test_a_login_in_use_is_renewed_after_a_day(client, monkeypatch):
    from app.api import deps

    await _register(client, "u@example.com")
    await _login(client, "u@example.com")
    # A new login is left alone.
    assert "access_token" not in (await client.get("/api/v1/auth/me")).cookies

    now = deps.time.time()
    monkeypatch.setattr(deps.time, "time", lambda: now + 60 * 60 * 25)
    renewed = await client.get("/api/v1/wishlists")
    assert "Max-Age=604800" in renewed.headers["set-cookie"]

    # A disabled account is refused, not renewed.
    await client.post("/api/v1/auth/logout")
    await _register(client, "b@example.com")
    await _login(client, "b@example.com")
    uid = (await client.get("/api/v1/auth/me")).json()["id"]
    blocked = client.cookies["access_token"]
    await _login(client, "u@example.com")
    await client.put(f"/api/v1/auth/users/{uid}", json={"is_active": False})
    client.cookies.clear()
    r = await client.get("/api/v1/auth/me", headers={"Cookie": f"access_token={blocked}"})
    assert r.status_code == 401 and "set-cookie" not in r.headers
