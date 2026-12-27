"""Links on items: only web addresses, because people click on each other's links."""
import pytest

from conftest import register_and_login


async def _add(client, **fields):
    wl = (await client.post("/api/v1/wishlists", json={"title": "List"})).json()
    return await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Wish", **fields}
    )


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        ("https://example.com/a?b=c", "https://example.com/a?b=c"),
        (" http://example.com ", "http://example.com"),
        ("example.com/a", "https://example.com/a"),
        ("//example.com/a", "https://example.com/a"),
        ("example.com:8080/a", "https://example.com:8080/a"),
        ("", None),
        (None, None),
    ],
)
async def test_web_links_are_kept(client, given, stored):
    await register_and_login(client)
    resp = await _add(client, url=given, image_url=given)
    assert resp.status_code == 201
    assert (resp.json()["url"], resp.json()["image_url"]) == (stored, stored)


@pytest.mark.parametrize("field", ["url", "image_url"])
@pytest.mark.parametrize("link", ["javascript:alert(1)", " JavaScript:x", "data:text/html,x"])
async def test_other_links_are_refused(client, field, link):
    await register_and_login(client)
    assert (await _add(client, **{field: link})).status_code == 422


async def test_a_picture_may_be_embedded(client):
    await register_and_login(client)
    picture = "data:image/gif;base64,R0lGODlhAQABAAAAACw="
    assert (await _add(client, image_url=picture)).json()["image_url"] == picture
