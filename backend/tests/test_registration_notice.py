"""Admins are told when somebody creates an account."""
from __future__ import annotations

import base64
import json
import os
import re

import http_ece
import httpx2
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from jose import jwt
from sqlalchemy import select

from app.core import admin_notice, mailer, web_push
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


async def _set(client, **values):
    assert (await client.put("/api/v1/settings", json={"values": values})).status_code == 200


@pytest.fixture
def ntfy(monkeypatch):
    sent = []

    async def _record(url, notice):
        sent.append((url, notice.text))

    monkeypatch.setattr(admin_notice, "_send_ntfy", _record)
    return sent


@pytest.fixture
def mail_server(monkeypatch):
    """Stands in for the mail server. Yields what it was told, in order."""
    log = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            log.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def starttls(self, context):
            log.append(("starttls",))

        def login(self, username, password):
            log.append(("login", username, password))

        def send_message(self, message):
            log.append(("send", message))

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    return log


class Browser:
    """The receiving side of a push subscription."""

    def __init__(self, name):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = os.urandom(16)
        self.endpoint = f"https://push.example.com/{name}"

    def subscription(self):
        point = self.key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        encode = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")  # noqa: E731
        return {
            "endpoint": self.endpoint,
            "expirationTime": None,
            "keys": {"p256dh": encode(point), "auth": encode(self.auth)},
        }

    def read(self, request):
        return json.loads(
            http_ece.decrypt(
                request.content, private_key=self.key, auth_secret=self.auth, version="aes128gcm"
            )
        )


@pytest.fixture
def push_service(monkeypatch):
    """Answers for the push service. Yields the requests, and the endpoints that are gone."""
    requests, gone = [], set()

    def _answer(request):
        requests.append(request)
        return httpx2.Response(410 if str(request.url) in gone else 201)

    client_class = httpx2.AsyncClient
    monkeypatch.setattr(
        admin_notice.httpx2,
        "AsyncClient",
        lambda **kw: client_class(transport=httpx2.MockTransport(_answer), **kw),
    )
    return requests, gone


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


async def test_ntfy_is_sent_only_when_configured(client, ntfy):
    await register_and_login(client)
    await _register(client, "anna@example.com", "Anna")
    assert ntfy == []

    await _set(client, REGISTRATION_NOTIFY_URL=TOPIC, DEFAULT_LOCALE="sv", SMTP_PASSWORD="pw")
    await _register(client, "bo@example.com", "Bo")
    assert ntfy == [(TOPIC, "Bo har skapat ett konto i WishDeck.")]

    # The address works like a password: members must not see it.
    await client.post(
        "/api/v1/auth/login", json={"username": "bo@example.com", "password": "S3cret!!"}
    )
    settings = (await client.get("/api/v1/settings")).json()["settings"]
    values = {s["key"]: s["value"] for s in settings}
    assert values["REGISTRATION_NOTIFY_URL"] != TOPIC
    assert values["SMTP_PASSWORD"] != "pw"
    public = (await client.get("/api/v1/settings/public")).json()
    assert not {"REGISTRATION_NOTIFY_URL", "SMTP_PASSWORD"} & public.keys()


async def test_unreachable_channels_do_not_stop_sign_up(client, caplog):
    await register_and_login(client)
    await _set(
        client,
        REGISTRATION_NOTIFY_URL="http://127.0.0.1:1/secret-topic",
        SMTP_HOST="127.0.0.1",
        SMTP_PORT=1,
    )
    await _register(client, "anna@example.com")
    logged = [r.getMessage() for r in caplog.records if r.name == admin_notice.logger.name]
    assert len(logged) == 2
    assert "secret-topic" not in "".join(logged)

    results = (await client.post("/api/v1/notifications/test")).json()["results"]
    assert results["ntfy"] and results["email"]


async def test_account_is_saved_before_the_messages_are_sent(
    client, session_factory, monkeypatch
):
    """A slow message must not keep the new person from logging in."""
    await register_and_login(client)
    await _set(client, REGISTRATION_NOTIFY_URL=TOPIC)
    saved = []

    async def _look_up(url, notice):
        async with session_factory() as session:
            saved.extend(await session.scalars(select(User.email).where(User.full_name == "Anna")))

    monkeypatch.setattr(admin_notice, "_send_ntfy", _look_up)
    await _register(client, "anna@example.com", "Anna")
    assert saved == ["anna@example.com"]


async def test_email_goes_to_every_active_admin(client, mail_server):
    await register_and_login(client)
    for email, role in (("second@example.com", "admin"), ("member@example.com", "user")):
        await client.post(
            "/api/v1/auth/users", json={"email": email, "password": "S3cret!!", "role": role}
        )
    await _set(
        client,
        SMTP_HOST="smtp.example.com",
        SMTP_USERNAME="wishdeck@example.com",
        SMTP_PASSWORD="pw",
        BASE_URL="https://wish.example.com",
    )
    await _register(client, "anna@example.com", "Anna\r\nÅberg")

    # The connection is encrypted before the password is sent.
    assert mail_server[:3] == [
        ("connect", "smtp.example.com", 587),
        ("starttls",),
        ("login", "wishdeck@example.com", "pw"),
    ]
    messages = [m for _, m in mail_server[3:]]
    assert sorted(m["To"] for m in messages) == ["owner@example.com", "second@example.com"]
    message = messages[0]
    assert message["From"] == "wishdeck@example.com"
    body = message.get_content()
    assert "Anna Åberg (anna@example.com) created an account" in body
    assert "https://wish.example.com/users" in body

    # It can be turned off, for those who only want email for password resets.
    mail_server.clear()
    await _set(client, NOTIFY_ADMINS_BY_EMAIL=False)
    await _register(client, "bo@example.com", "Bo")
    assert mail_server == []

    # A test only goes to the admin who asks for it.
    mail_server.clear()
    test = await client.post("/api/v1/notifications/test")
    assert test.json() == {"results": {"email": None}}
    assert [m[1]["To"] for m in mail_server if m[0] == "send"] == ["owner@example.com"]


async def test_resend_is_used_when_it_has_a_key(client, monkeypatch, mail_server):
    requests = []

    def _answer(request):
        requests.append(request)
        if b"second@" in request.content:
            return httpx2.Response(403, json={"message": "Verify a domain first"})
        return httpx2.Response(200, json={"id": "1"})

    client_class = httpx2.AsyncClient
    monkeypatch.setattr(
        admin_notice.httpx2,
        "AsyncClient",
        lambda **kw: client_class(transport=httpx2.MockTransport(_answer), **kw),
    )
    await register_and_login(client)
    second = {"email": "second@example.com", "password": "S3cret!!", "role": "admin"}
    await client.post("/api/v1/auth/users", json=second)
    await _set(client, RESEND_API_KEY="re_123", SMTP_HOST="smtp.example.com")
    await _register(client, "anna@example.com", "Anna")

    assert mail_server == []
    assert len(requests) == 2  # one admin's failure does not stop the other
    assert str(requests[0].url) == "https://api.resend.com/emails"
    assert requests[0].headers["authorization"] == "Bearer re_123"
    sent = [json.loads(r.content) for r in requests]
    assert sorted(m["to"][0] for m in sent) == ["owner@example.com", "second@example.com"]
    assert sent[0]["from"] == "WishDeck <onboarding@resend.dev>"
    assert "Anna (anna@example.com) created an account" in sent[0]["text"]

    # The test shows what Resend says is wrong.
    await _set(client, EMAIL_FROM="wishdeck@example.com")
    await client.post(
        "/api/v1/auth/login", json={"username": "second@example.com", "password": "S3cret!!"}
    )
    test = await client.post("/api/v1/notifications/test")
    assert test.json() == {"results": {"email": "Verify a domain first"}}
    assert json.loads(requests[-1].content)["from"] == "wishdeck@example.com"


async def test_cleared_mail_port_falls_back_to_the_default(client):
    await register_and_login(client)
    await _set(client, SMTP_PORT="")
    settings = (await client.get("/api/v1/settings")).json()["settings"]
    assert next(s["value"] for s in settings if s["key"] == "SMTP_PORT") == 587


async def test_browser_push_reaches_the_admin(client, push_service):
    requests, gone = push_service
    await register_and_login(client)
    phone, old_laptop = Browser("phone"), Browser("laptop")
    key = (await client.get("/api/v1/notifications/push/key")).json()["public_key"]
    for browser in (phone, old_laptop, phone):  # subscribing twice changes nothing
        resp = await client.post(
            "/api/v1/notifications/push/subscribe", json=browser.subscription()
        )
        assert resp.status_code == 204
    assert (await client.get("/api/v1/notifications/push/key")).json()["public_key"] == key
    settings = (await client.get("/api/v1/settings")).text
    assert "WEB_PUSH_PRIVATE_KEY" not in settings

    gone.add(old_laptop.endpoint)
    await _register(client, "anna@example.com", "Anna")
    assert len(requests) == 2
    request = next(r for r in requests if str(r.url) == phone.endpoint)
    assert phone.read(request) == {
        "title": "New account in WishDeck",
        "body": "Anna created an account in WishDeck.",
        "url": "/users",
    }
    token, used_key = re.fullmatch(r"vapid t=(\S+), k=(\S+)", request.headers["authorization"]).groups()
    assert used_key == key
    point = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), web_push.b64decode(key))
    pem = point.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    claims = jwt.decode(token, pem, algorithms=["ES256"], audience="https://push.example.com")
    assert claims["sub"].startswith("https://")

    # The browser that is gone is not tried again.
    requests.clear()
    await _register(client, "bo@example.com", "Bo")
    assert [str(r.url) for r in requests] == [phone.endpoint]

    requests.clear()
    await client.post(
        "/api/v1/notifications/push/unsubscribe", json={"endpoint": phone.endpoint}
    )
    await _register(client, "eva@example.com", "Eva")
    assert requests == []


async def test_push_stops_when_someone_is_no_longer_admin(client, push_service):
    requests, _gone = push_service
    await register_and_login(client)
    second = await client.post(
        "/api/v1/auth/users",
        json={"email": "second@example.com", "password": "S3cret!!", "role": "admin"},
    )
    login = {"username": "second@example.com", "password": "S3cret!!"}
    await client.post("/api/v1/auth/login", json=login)
    await client.get("/api/v1/notifications/push/key")
    await client.post(
        "/api/v1/notifications/push/subscribe", json=Browser("second").subscription()
    )
    await client.post(
        "/api/v1/auth/login", json={"username": "owner@example.com", "password": "S3cret!!"}
    )
    await client.put(f"/api/v1/auth/users/{second.json()['id']}", json={"role": "user"})
    await _register(client, "anna@example.com")
    assert requests == []


async def test_only_admins_can_set_up_notifications(client):
    await register_and_login(client)
    await register_and_login(client, "member@example.com")  # now signed in as a member
    api = "/api/v1/notifications"
    assert (await client.get(f"{api}/push/key")).status_code == 403
    assert (await client.post(f"{api}/test")).status_code == 403
    subscribe = await client.post(f"{api}/push/subscribe", json=Browser("x").subscription())
    assert subscribe.status_code == 403


async def test_push_subscription_is_checked(client):
    await register_and_login(client)
    good = Browser("x").subscription()
    for bad in (
        {**good, "endpoint": "http://localhost/x"},
        {**good, "keys": {**good["keys"], "p256dh": "AAAA"}},
    ):
        resp = await client.post("/api/v1/notifications/push/subscribe", json=bad)
        assert resp.status_code == 422
