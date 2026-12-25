"""Who may fetch links, what may be fetched, and how prices are read."""
from __future__ import annotations

import socket

import httpx2
import pytest

from app.api.v1 import utils
from conftest import register_and_login


async def test_fetching_links_requires_login(client):
    scrape = await client.post("/api/v1/utils/scrape-link", json={"url": "https://example.com"})
    extract = await client.post(
        "/api/v1/utils/extract-links", json={"text": "A https://example.com"}
    )
    assert scrape.status_code == 401 and extract.status_code == 401

    await register_and_login(client)
    extract = await client.post(
        "/api/v1/utils/extract-links", json={"text": "A https://example.com"}
    )
    assert extract.status_code == 200


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/docs",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
    ],
)
async def test_internal_addresses_are_refused(client, url):
    await register_and_login(client)
    r = await client.post("/api/v1/utils/scrape-link", json={"url": url})
    assert r.status_code == 502
    assert "public website" in r.json()["detail"]


async def test_hostname_that_resolves_to_internal_address_is_refused(monkeypatch):
    import asyncio

    async def fake_getaddrinfo(host, port, **_):
        ip = {"public.test": "93.184.216.34", "inside.test": "10.0.0.5"}[host]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", fake_getaddrinfo)
    await utils._refuse_internal_hosts(httpx2.Request("GET", "https://public.test/"))
    with pytest.raises(utils.ScrapeFetchError):
        await utils._refuse_internal_hosts(httpx2.Request("GET", "https://inside.test/"))


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1.299 kr", 1299),
        ("1,299 SEK", 1299),
        ("1.299.000 kr", 1299000),
        ("1 299 kr", 1299),
        ("1.299,50 kr", 1299.5),
        ("12,995.00 SEK", 12995),
        ("1299.00 SEK", 1299),
        ("99,90 kr", 99.9),
        ("0.999 SEK", 0.999),
    ],
)
def test_price_separators(text, value):
    assert utils._parse_amount(text) == (value, "SEK")
