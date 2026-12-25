from __future__ import annotations

from datetime import datetime, timezone

from conftest import register_and_login


def _enable(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_GIFT_EXCHANGE", "true")


async def test_gift_exchange_flow(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)

    me = (await client.get("/api/v1/auth/me")).json()

    # Create group + global people: two siblings (family A) and two cousins (B).
    group = (await client.post("/api/v1/gift-exchange/groups", json={"name": "Family"})).json()
    gid = group["id"]

    alice = (await client.post("/api/v1/people", json={"name": "Alice", "family": "A"})).json()
    bob = (await client.post("/api/v1/people", json={"name": "Bob", "family": "A"})).json()
    c1 = (await client.post("/api/v1/people", json={"name": "Cousin1", "family": "B"})).json()
    c2 = (await client.post("/api/v1/people", json={"name": "Cousin2", "family": "B"})).json()
    names = {p["id"]: p["name"] for p in (alice, bob, c1, c2)}

    for pid in (alice["id"], bob["id"], c1["id"], c2["id"]):
        r = await client.post(
            f"/api/v1/gift-exchange/groups/{gid}/members", json={"person_id": pid}
        )
        assert r.status_code == 201, r.text

    # Same person cannot be added twice.
    dup = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/members", json={"person_id": alice["id"]}
    )
    assert dup.status_code == 201

    # Owner list + detail surfaces members (regression: model_validate(update=)).
    groups = (await client.get("/api/v1/gift-exchange/groups")).json()
    assert any(g["id"] == gid and len(g["members"]) == 4 for g in groups)
    detail = (await client.get(f"/api/v1/gift-exchange/groups/{gid}")).json()
    assert {m["id"] for m in detail["members"]} == {
        alice["id"], bob["id"], c1["id"], c2["id"]
    }

    # Run the draw.
    draw = (await client.post(f"/api/v1/gift-exchange/groups/{gid}/draw")).json()
    assert draw["unsolvable"] is False
    assert draw["year"] == datetime.now(timezone.utc).year
    assigns = {a["giver_id"]: a["receiver_id"] for a in draw["assignments"]}
    assert set(assigns) == {alice["id"], bob["id"], c1["id"], c2["id"]}

    # No intra-family pairing (siblings A never paired with A, cousins B with B).
    fam = {alice["id"]: "A", bob["id"]: "A", c1["id"]: "B", c2["id"]: "B"}
    for giver, receiver in assigns.items():
        assert fam[giver] != fam[receiver]

    # A second draw for the same year replaces the previous one.
    draw2 = (await client.post(f"/api/v1/gift-exchange/groups/{gid}/draw")).json()
    assert len(draw2["assignments"]) == 4

    # Assignments are persisted and retrievable.
    fetched = (await client.get(f"/api/v1/gift-exchange/groups/{gid}/assignments")).json()
    assert len(fetched) == 4

    # A linked member can read their own assignment (against the current draw).
    await client.put(f"/api/v1/people/{alice['id']}", json={"user_id": me["id"]})
    current = {a["giver_id"]: a["receiver_id"] for a in draw2["assignments"]}
    my = (await client.get(f"/api/v1/gift-exchange/groups/{gid}/assignment/me")).json()
    assert my["receiver_name"] == names[current[alice["id"]]]

    # Removing a member works.
    rm = await client.delete(
        f"/api/v1/gift-exchange/groups/{gid}/members/{bob['id']}"
    )
    assert rm.status_code == 204


async def test_people_families_endpoint(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)

    await client.post("/api/v1/people", json={"name": "A", "family": "Smith"})
    await client.post("/api/v1/people", json={"name": "B", "family": "Smith"})
    await client.post("/api/v1/people", json={"name": "C", "family": "Jones"})
    await client.post("/api/v1/people", json={"name": "D"})

    families = (await client.get("/api/v1/people/families")).json()
    assert families == ["Jones", "Smith"]


async def test_history_avoids_previous_pairs(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)

    group = (await client.post("/api/v1/gift-exchange/groups", json={"name": "G"})).json()
    gid = group["id"]
    a = (await client.post("/api/v1/people", json={"name": "A"})).json()
    b = (await client.post("/api/v1/people", json={"name": "B"})).json()
    c = (await client.post("/api/v1/people", json={"name": "C"})).json()
    for pid in (a["id"], b["id"], c["id"]):
        await client.post(
            f"/api/v1/gift-exchange/groups/{gid}/members", json={"person_id": pid}
        )

    prev_year = datetime.now(timezone.utc).year - 1
    hist = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/assignments",
        json={
            "year": prev_year,
            "assignments": [
                {"giver_id": a["id"], "receiver_id": b["id"]},
                {"giver_id": b["id"], "receiver_id": c["id"]},
                {"giver_id": c["id"], "receiver_id": a["id"]},
            ],
        },
    )
    assert hist.status_code == 201, hist.text
    assert (await client.get(f"/api/v1/gift-exchange/groups/{gid}/history")).json() == [
        prev_year
    ]

    draw = (await client.post(f"/api/v1/gift-exchange/groups/{gid}/draw")).json()
    assert draw["unsolvable"] is False
    pairs = {(x["giver_id"], x["receiver_id"]) for x in draw["assignments"]}
    assert (a["id"], b["id"]) not in pairs
    assert (b["id"], c["id"]) not in pairs
    assert (c["id"], a["id"]) not in pairs

    # Re-posting the same year replaces, not duplicates.
    hist2 = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/assignments",
        json={
            "year": prev_year,
            "assignments": [
                {"giver_id": a["id"], "receiver_id": b["id"]},
                {"giver_id": b["id"], "receiver_id": c["id"]},
                {"giver_id": c["id"], "receiver_id": a["id"]},
            ],
        },
    )
    assert hist2.status_code == 201
    assert len(hist2.json()) == 3

    # Non-member pairing is rejected.
    bad = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/assignments",
        json={
            "year": prev_year,
            "assignments": [{"giver_id": a["id"], "receiver_id": "does-not-exist"}],
        },
    )
    assert bad.status_code == 422


async def test_gift_exchange_feature_flag_gate(client, monkeypatch):
    await register_and_login(client)
    r = await client.get("/api/v1/gift-exchange/groups")
    assert r.status_code == 403

    r2 = await client.get("/api/v1/people")
    assert r2.status_code == 403

    _enable(monkeypatch)
    assert (await client.get("/api/v1/gift-exchange/groups")).status_code == 200
    assert (await client.get("/api/v1/people")).status_code == 200


async def test_wishlist_person_link_and_uniqueness(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)

    person = (await client.post("/api/v1/people", json={"name": "Eve"})).json()
    pid = person["id"]

    wl1 = (await client.post("/api/v1/wishlists", json={"title": "W1"})).json()
    wl2 = (await client.post("/api/v1/wishlists", json={"title": "W2"})).json()

    # Link wl1 to the person.
    r = await client.put(f"/api/v1/wishlists/{wl1['id']}", json={"person_id": pid})
    assert r.status_code == 200, r.text
    assert r.json()["person_id"] == pid

    # Linking a second wishlist to the same person must unlink the first.
    r2 = await client.put(f"/api/v1/wishlists/{wl2['id']}", json={"person_id": pid})
    assert r2.status_code == 200
    assert r2.json()["person_id"] == pid

    reloaded = (await client.get(f"/api/v1/wishlists/{wl1['id']}")).json()
    assert reloaded["person_id"] is None

    # Unlinking via null works.
    r3 = await client.put(f"/api/v1/wishlists/{wl2['id']}", json={"person_id": None})
    assert r3.status_code == 200
    assert r3.json()["person_id"] is None


async def test_assignment_includes_receiver_wishlist_slug(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)

    me = (await client.get("/api/v1/auth/me")).json()
    group = (await client.post("/api/v1/gift-exchange/groups", json={"name": "G"})).json()
    gid = group["id"]

    giver = (await client.post("/api/v1/people", json={"name": "Giver"})).json()
    receiver = (await client.post("/api/v1/people", json={"name": "Receiver"})).json()
    for pid in (giver["id"], receiver["id"]):
        await client.post(
            f"/api/v1/gift-exchange/groups/{gid}/members", json={"person_id": pid}
        )

    # Receiver gets a linked wishlist.
    wl = (await client.post("/api/v1/wishlists", json={"title": "Receiver gifts"})).json()
    link = await client.put(
        f"/api/v1/wishlists/{wl['id']}", json={"person_id": receiver["id"]}
    )
    assert link.status_code == 200

    # Manually set the draw so we know the pairing.
    set_r = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/assignments",
        json={
            "year": datetime.now(timezone.utc).year,
            "assignments": [
                {"giver_id": giver["id"], "receiver_id": receiver["id"]}
            ],
        },
    )
    assert set_r.status_code == 201, set_r.text
    assigns = set_r.json()
    assert assigns[0]["receiver_wishlist_slug"] == wl["slug"]

    fetched = (await client.get(f"/api/v1/gift-exchange/groups/{gid}/assignments")).json()
    assert fetched[0]["receiver_wishlist_slug"] == wl["slug"]

    # The linked member sees the slug in their own assignment too.
    await client.put(f"/api/v1/people/{giver['id']}", json={"user_id": me["id"]})
    mine = (await client.get(f"/api/v1/gift-exchange/groups/{gid}/assignment/me")).json()
    assert mine["receiver_wishlist_slug"] == wl["slug"]



async def test_members_see_full_assignment_list_when_enabled(client, monkeypatch):
    _enable(monkeypatch)
    await register_and_login(client)
    gid = (
        await client.post("/api/v1/gift-exchange/groups", json={"name": "Family"})
    ).json()["id"]

    ids = {}
    for name in ("Alice", "Bob", "Carol"):
        person = (await client.post("/api/v1/people", json={"name": name})).json()
        ids[name] = person["id"]
        await client.post(
            f"/api/v1/gift-exchange/groups/{gid}/members", json={"person_id": person["id"]}
        )
    pairs = {"Alice": "Bob", "Bob": "Carol", "Carol": "Alice"}
    wl = (await client.post("/api/v1/wishlists", json={"title": "Carol's list"})).json()
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"person_id": ids["Carol"]})
    r = await client.post(
        f"/api/v1/gift-exchange/groups/{gid}/assignments",
        json={
            "year": datetime.now(timezone.utc).year,
            "assignments": [
                {"giver_id": ids[g], "receiver_id": ids[to]} for g, to in pairs.items()
            ],
        },
    )
    assert r.status_code == 201, r.text
    url = f"/api/v1/gift-exchange/groups/{gid}"

    # A signed-in user outside the group cannot see the list.
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email="alice@example.com")
    alice = (await client.get("/api/v1/auth/me")).json()
    assert (await client.get(f"{url}/assignments")).status_code == 404

    # Linked to a person in the group they see only their own pairing by default.
    await client.post("/api/v1/auth/logout")
    await register_and_login(client)
    link = await client.put(f"/api/v1/people/{ids['Alice']}", json={"user_id": alice["id"]})
    assert link.status_code == 200, link.text
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email="alice@example.com")

    assert (await client.get(f"{url}/assignments")).status_code == 403
    detail = (await client.get(url)).json()
    assert detail["show_assignments"] is False
    assert detail["my_assignment"]["receiver_name"] == "Bob"
    # Members cannot turn the setting on themselves.
    assert (await client.put(url, json={"show_assignments": True})).status_code == 403

    # The organizer turns it on without touching the name.
    await client.post("/api/v1/auth/logout")
    await register_and_login(client)
    updated = await client.put(url, json={"show_assignments": True})
    assert updated.status_code == 200, updated.text
    assert updated.json()["show_assignments"] is True
    assert updated.json()["name"] == "Family"
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email="alice@example.com")

    listed = await client.get(f"{url}/assignments")
    assert listed.status_code == 200, listed.text
    assert {a["giver_name"]: a["receiver_name"] for a in listed.json()} == pairs
    # Other people's wishlist slugs are not exposed through the list.
    assert all(a["receiver_wishlist_slug"] is None for a in listed.json())

    # Still read-only.
    assert (await client.post(f"{url}/draw")).status_code == 403
    assert (
        await client.post(f"{url}/assignments", json={"year": 2020, "assignments": []})
    ).status_code == 403
