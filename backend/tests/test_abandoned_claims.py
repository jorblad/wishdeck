"""Claims whose claimer can no longer release them."""
from __future__ import annotations

from conftest import register_and_login


async def _as(client, name):
    """Sign in as ``name`` (created on first use); None means signed out."""
    await client.post("/api/v1/auth/logout")
    if name:
        await register_and_login(client, email=f"{name}@example.com")
        return (await client.get("/api/v1/auth/me")).json()["id"]


async def _list_with_item(client, visibility="unlisted"):
    wl = (await client.post(
        "/api/v1/wishlists", json={"title": "L", "visibility": visibility}
    )).json()
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Book"}
    )).json()
    return f"/api/v1/wishlists/public/{wl['slug']}", f"/api/v1/wishlists/items/{item['id']}/claim"


async def _item(client, url):
    return (await client.get(url)).json()["items"][0]


async def test_a_claim_without_an_account_can_be_released_by_other_givers(client):
    await _as(client, "owner")
    url, claim = await _list_with_item(client)
    await _as(client, None)
    assert (await client.post(claim, params={"claimer_name": "Grandma"})).status_code == 200

    # Not by another visitor, nor by the recipient, who must not learn about it.
    assert (await _item(client, url))["claim_abandoned"] is False
    assert (await client.delete(claim)).status_code == 403
    await _as(client, "owner")
    assert (await _item(client, url))["claim_abandoned"] is False
    assert (await client.delete(claim)).status_code == 403

    await _as(client, "giver")
    assert (await _item(client, url))["claim_abandoned"] is True
    assert (await client.delete(claim)).status_code == 204
    assert (await _item(client, url))["status"] == "open"


async def test_a_claim_is_abandoned_when_the_account_is_gone(client):
    await _as(client, "admin")
    url, claim = await _list_with_item(client)
    for name, close in (
        ("disabled", lambda uid: client.put(uid, json={"is_active": False})),
        ("deleted", lambda uid: client.delete(uid)),
    ):
        uid = await _as(client, name)
        assert (await client.post(claim)).status_code == 200

        # While the account works, only its owner can release the claim.
        await _as(client, "giver")
        assert (await _item(client, url))["claim_abandoned"] is False
        assert (await client.delete(claim)).status_code == 403

        await _as(client, "admin")
        assert (await close(f"/api/v1/auth/users/{uid}")).status_code < 300
        await _as(client, "giver")
        assert (await _item(client, url))["claim_abandoned"] is True
        assert (await client.delete(claim)).status_code == 204


async def test_abandoned_claims_on_a_hidden_list_are_out_of_reach(client):
    await _as(client, "owner")
    _, claim = await _list_with_item(client)
    await _as(client, None)
    await client.post(claim)
    await _as(client, "owner")
    wl = (await client.get("/api/v1/wishlists")).json()[0]
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"visibility": "private"})
    await _as(client, "stranger")
    assert (await client.delete(claim)).status_code == 404
