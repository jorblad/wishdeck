"""What happens to shared data when an account is deleted."""
from __future__ import annotations

from datetime import datetime, timezone

from conftest import register_and_login

GROUPS = "/api/v1/gift-exchange/groups"


async def _as(client, name):
    """Sign in as ``name`` (created on first use) and return their user id."""
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email=f"{name}@example.com")
    return (await client.get("/api/v1/auth/me")).json()["id"]


async def test_the_admin_takes_over_gift_groups(client, monkeypatch):
    monkeypatch.setenv("ENABLE_GIFT_EXCHANGE", "true")
    admin_id = await _as(client, "admin")  # the first user is the admin
    anna_id = await _as(client, "anna")
    organizer_id = await _as(client, "organizer")
    gid = (await client.post(GROUPS, json={"name": "Family"})).json()["id"]
    people = []
    for name, uid in (("Anna", anna_id), ("Olle", organizer_id)):
        r = await client.post(f"{GROUPS}/{gid}/members", json={"name": name, "user_id": uid})
        people.append(r.json())
    await client.post(f"{GROUPS}/{gid}/draw")

    # Anna's list is private, but shared with the organizer.
    await _as(client, "anna")
    wl = (await client.post("/api/v1/wishlists", json={"title": "Anna's"})).json()
    shares = f"/api/v1/wishlists/{wl['id']}/shares"
    await client.post(shares, json={"user_id": organizer_id, "can_edit": False})

    await _as(client, "admin")
    assert (await client.delete(f"/api/v1/auth/users/{organizer_id}")).status_code == 204

    group = (await client.get(f"{GROUPS}/{gid}")).json()
    assert group["owner_id"] == admin_id
    linked = {m["name"]: m["user_id"] for m in group["members"]}
    assert linked == {"Anna": anna_id, "Olle": None}
    year = datetime.now(timezone.utc).year
    draw = (await client.get(f"{GROUPS}/{gid}/assignments", params={"year": year})).json()
    assert len(draw) == 2

    # Anna still has her assignment, and her list no longer names the account.
    await _as(client, "anna")
    mine = (await client.get(f"{GROUPS}/{gid}")).json()["my_assignment"]
    assert mine["receiver_name"] == "Olle"
    assert (await client.get(shares)).json() == []
