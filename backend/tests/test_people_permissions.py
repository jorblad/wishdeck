"""Who may change the people in the gift exchange, and see their private lists."""
from __future__ import annotations

import pytest

from conftest import register_and_login

PEOPLE = "/api/v1/people"
GROUPS = "/api/v1/gift-exchange/groups"


@pytest.fixture(autouse=True)
def _enable(monkeypatch):
    monkeypatch.setenv("ENABLE_GIFT_EXCHANGE", "true")


async def _as(client, name):
    """Sign in as ``name`` (created on first use) and return their user id."""
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email=f"{name}@example.com")
    return (await client.get("/api/v1/auth/me")).json()["id"]


async def _person(client, name, **extra):
    r = await client.post(PEOPLE, json={"name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()


async def test_only_admin_creator_or_the_person_can_edit(client):
    await _as(client, "admin")  # the first user is the admin
    anna_id = await _as(client, "anna")
    stranger_id = await _as(client, "stranger")
    await _as(client, "organizer")
    anna = await _person(client, "Anna", user_id=anna_id, family="A")
    url = f"{PEOPLE}/{anna['id']}"

    # Adding Anna to a group of one's own must not give the right to edit her.
    await _as(client, "stranger")
    gid = (await client.post(GROUPS, json={"name": "Mine"})).json()["id"]
    added = await client.post(f"{GROUPS}/{gid}/members", json={"person_id": anna["id"]})
    assert added.status_code == 201 and added.json()["can_edit"] is False
    assert (await client.put(url, json={"user_id": stranger_id})).status_code == 403
    assert (await client.put(url, json={"name": "X"})).status_code == 403
    assert (await client.delete(url)).status_code == 403
    listed = (await client.get(PEOPLE)).json()[0]
    assert listed["user_id"] == anna_id and listed["can_edit"] is False
    fake = (await client.post("/api/v1/wishlists", json={"title": "Fake"})).json()
    link = await client.put(f"/api/v1/wishlists/{fake['id']}", json={"person_id": anna["id"]})
    assert link.status_code == 403

    # Anna can fix her name but not give her place to somebody else.
    await _as(client, "anna")
    assert (await client.put(url, json={"name": "Anna B"})).status_code == 200
    assert (await client.put(url, json={"user_id": stranger_id})).status_code == 403
    for name in ("organizer", "admin"):
        await _as(client, name)
        r = await client.put(url, json={"family": name})
        assert r.status_code == 200 and r.json()["family"] == name


async def test_family_and_user_link_can_be_cleared(client):
    uid = await _as(client, "admin")
    p = await _person(client, "P", user_id=uid, family="F")
    renamed = (await client.put(f"{PEOPLE}/{p['id']}", json={"name": "Q"})).json()
    assert renamed["family"] == "F" and renamed["user_id"] == uid
    r = await client.put(f"{PEOPLE}/{p['id']}", json={"family": None, "user_id": None})
    assert r.json()["family"] is None and r.json()["user_id"] is None


async def test_user_can_only_be_linked_to_one_person(client):
    uid = await _as(client, "admin")
    await _person(client, "First", user_id=uid)
    second = await _person(client, "Second")
    body = {"name": "Third", "user_id": uid}
    gid = (await client.post(GROUPS, json={"name": "G"})).json()["id"]
    assert (await client.post(PEOPLE, json=body)).status_code == 409
    assert (await client.post(f"{GROUPS}/{gid}/members", json=body)).status_code == 409
    r = await client.put(f"{PEOPLE}/{second['id']}", json={"user_id": uid})
    assert r.status_code == 409


async def test_delete_person(client):
    await _as(client, "admin")
    p = await _person(client, "P")
    wl = (await client.post("/api/v1/wishlists", json={"title": "L"})).json()
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"person_id": p["id"]})
    gid = (await client.post(GROUPS, json={"name": "G"})).json()["id"]
    await client.post(f"{GROUPS}/{gid}/members", json={"person_id": p["id"]})

    url = f"{PEOPLE}/{p['id']}"
    assert (await client.delete(url)).status_code == 409  # still in a group
    await client.delete(f"{GROUPS}/{gid}/members/{p['id']}")
    assert (await client.delete(url)).status_code == 204
    assert (await client.get(url)).status_code == 404
    assert (await client.get(f"/api/v1/wishlists/{wl['id']}")).json()["person_id"] is None


async def test_assigned_giver_can_open_and_claim_from_private_list(client):
    await _as(client, "admin")
    anna_id = await _as(client, "anna")
    erik_id = await _as(client, "erik")
    await _as(client, "organizer")
    anna = await _person(client, "Anna", user_id=anna_id)
    erik = await _person(client, "Erik", user_id=erik_id)

    await _as(client, "anna")
    wl = (await client.post("/api/v1/wishlists", json={"title": "Private"})).json()
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"person_id": anna["id"]})
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Book"}
    )).json()
    public_url = f"/api/v1/wishlists/public/{wl['slug']}"
    claim_url = f"/api/v1/wishlists/items/{item['id']}/claim"

    async def draw(organizer):
        await _as(client, organizer)
        gid = (await client.post(GROUPS, json={"name": "G"})).json()["id"]
        for p in (anna, erik):
            await client.post(f"{GROUPS}/{gid}/members", json={"person_id": p["id"]})
        assert len((await client.post(f"{GROUPS}/{gid}/draw")).json()["assignments"]) == 2

    # A draw that Erik arranges himself must not open Anna's private list.
    await draw("erik")
    assert (await client.get(public_url)).status_code == 403
    assert (await client.post(claim_url)).status_code == 404

    await draw("organizer")
    assert (await client.get(public_url)).status_code == 403  # not the giver
    await _as(client, "erik")
    seen = await client.get(public_url)
    assert seen.status_code == 200
    assert seen.json()["can_edit"] is False
    assert (await client.post(claim_url)).status_code == 200


async def test_draw_stays_visible_after_new_year(client, monkeypatch):
    from datetime import date

    from app.api.v1 import gift_exchange

    today = date(2026, 12, 20)
    monkeypatch.setattr(gift_exchange, "_today", lambda: today)
    await _as(client, "admin")
    anna_id = await _as(client, "anna")
    organizer_id = await _as(client, "organizer")
    anna = await _person(client, "Anna", user_id=anna_id)
    me = await _person(client, "Me", user_id=organizer_id)
    gid = (await client.post(GROUPS, json={"name": "G"})).json()["id"]
    for p in (anna, me):
        await client.post(f"{GROUPS}/{gid}/members", json={"person_id": p["id"]})
    await client.post(f"{GROUPS}/{gid}/draw")

    await _as(client, "anna")
    wl = (await client.post(
        "/api/v1/wishlists", json={"title": "Private", "person_id": anna["id"]}
    )).json()
    assert wl["person_id"] == anna["id"]

    await _as(client, "organizer")
    mine_url = f"{GROUPS}/{gid}/assignment/me"
    list_url = f"/api/v1/wishlists/public/{wl['slug']}"
    for today in (date(2027, 1, 1), date(2027, 2, 28)):
        mine = await client.get(mine_url)
        assert mine.status_code == 200 and mine.json()["year"] == 2026
        assert len((await client.get(f"{GROUPS}/{gid}/assignments")).json()) == 2
        assert (await client.get(list_url)).status_code == 200

    today = date(2027, 3, 1)
    assert (await client.get(mine_url)).status_code == 404
    assert (await client.get(list_url)).status_code == 403


async def test_creating_a_list_cannot_take_over_someones_link(client):
    await _as(client, "admin")
    anna = await _person(client, "Anna")
    first = await client.post(
        "/api/v1/wishlists", json={"title": "Real", "person_id": anna["id"]}
    )
    assert first.status_code == 201
    await _as(client, "stranger")
    r = await client.post("/api/v1/wishlists", json={"title": "Fake", "person_id": anna["id"]})
    assert r.status_code == 403
