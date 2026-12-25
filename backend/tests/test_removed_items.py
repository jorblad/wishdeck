"""Deleting an item that somebody has claimed."""
from __future__ import annotations

import pytest

from conftest import register_and_login

LISTS = "/api/v1/wishlists"


async def _as(client, name):
    await client.post("/api/v1/auth/logout")
    if name:
        await register_and_login(client, email=f"{name}@example.com")


@pytest.fixture
async def wishlist(client):
    """A public list owned by ``owner`` with one item."""
    await _as(client, "owner")
    wl = (await client.post(LISTS, json={"title": "L", "visibility": "public"})).json()
    item = (await client.post(f"{LISTS}/{wl['id']}/items", json={"title": "Book"})).json()
    return {
        "own": f"{LISTS}/{wl['id']}",
        "link": f"{LISTS}/public/{wl['slug']}",
        "item": f"{LISTS}/items/{item['id']}",
    }


async def _items(client, url):
    r = await client.get(url, params={"include_archived": True})
    return r.json()["items"]


async def test_an_unclaimed_item_is_gone(client, wishlist):
    assert (await client.delete(wishlist["item"])).status_code == 204
    await _as(client, "giver")
    assert await _items(client, wishlist["link"]) == []


async def test_givers_learn_that_a_claimed_item_was_deleted(client, wishlist):
    await _as(client, "giver")
    await client.post(f"{wishlist['item']}/claim")

    # The owner cannot tell that anything is different.
    await _as(client, "owner")
    assert (await client.delete(wishlist["item"])).status_code == 204
    assert await _items(client, wishlist["own"]) == []
    assert await _items(client, wishlist["link"]) == []
    assert (await client.get(LISTS)).json()[0]["items"] == []
    updated = await client.put(wishlist["own"], json={"title": "New"})
    assert updated.json()["items"] == []
    assert (await client.put(wishlist["item"], json={"title": "X"})).status_code == 404
    assert (await client.delete(wishlist["item"])).status_code == 404
    assert (await client.get(f"{LISTS}/public")).json()[0]["item_count"] == 0

    await _as(client, "giver")
    [item] = await _items(client, wishlist["link"])
    assert item["removed"] is True and item["claimed_by_me"] is True
    assert (await client.post(f"{wishlist['item']}/purchase")).status_code == 200

    # It disappears for good once the giver lets go of it.
    assert (await client.delete(f"{wishlist['item']}/claim")).status_code == 204
    assert await _items(client, wishlist["link"]) == []
    assert (await client.post(f"{wishlist['item']}/claim")).status_code == 404
