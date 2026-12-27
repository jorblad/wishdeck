from __future__ import annotations

from conftest import register_and_login
from app.api.v1.utils import parse_bulk_items


async def _make_wishlist(client, visibility="public", allow_claims=True):
    r = await client.post(
        "/api/v1/wishlists",
        json={"title": "Birthday", "visibility": visibility, "allow_claims": allow_claims},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_crud_wishlist_and_items(client):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="private")

    cat = (await client.post(f"/api/v1/wishlists/{wl['id']}/categories",
                             json={"name": "Books", "color": "#ff0000"})).json()
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items",
        json={"title": "Cool Book", "category_id": cat["id"], "price": 19.9, "currency": "USD"},
    )).json()
    assert item["title"] == "Cool Book" and item["status"] == "open"


async def test_public_view_requires_visibility(client):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="private")

    # The owner can open the link of their own private list, a visitor cannot.
    url = f"/api/v1/wishlists/public/{wl['slug']}"
    assert (await client.get(url)).status_code == 200
    await client.post("/api/v1/auth/logout")
    assert (await client.get(url)).status_code == 403

    # Make it public and fetch anonymously.
    await register_and_login(client)
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"visibility": "public"})
    await client.post("/api/v1/auth/logout")
    anon = (await client.get(f"/api/v1/wishlists/public/{wl['slug']}"))
    assert anon.status_code == 200


async def _login(client, email):
    """Switch the client to another (possibly new) user; None means signed out."""
    await client.post("/api/v1/auth/logout")
    if email:
        await register_and_login(client, email=email)


async def _add_item(client, wl, title="Gift"):
    r = await client.post(f"/api/v1/wishlists/{wl['id']}/items", json={"title": title})
    assert r.status_code == 201, r.text
    return r.json()


def _claim_url(item):
    return f"/api/v1/wishlists/items/{item['id']}/claim"


async def test_claim_respects_flag(client, monkeypatch):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="public", allow_claims=True)
    item = await _add_item(client, wl)
    item2 = await _add_item(client, wl, "Gift2")

    # The list is for the owner, so they cannot claim from it.
    assert (await client.post(_claim_url(item))).status_code == 403

    await _login(client, "giver@example.com")
    claim = await client.post(_claim_url(item))
    assert claim.status_code == 200
    assert claim.json()["status"] == "claimed"

    # When ALLOW_PUBLIC_CLAIMS is disabled, anonymous claiming is blocked.
    monkeypatch.setenv("ALLOW_PUBLIC_CLAIMS", "false")
    await _login(client, None)
    assert (await client.post(_claim_url(item2))).status_code == 403

    # An authenticated user may still claim.
    await _login(client, "giver@example.com")
    assert (await client.post(_claim_url(item2))).status_code == 200


async def test_global_claims_switch_blocks_everyone(client, monkeypatch):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="public", allow_claims=True)
    item = await _add_item(client, wl)
    locked = await _make_wishlist(client, visibility="public", allow_claims=False)
    locked_item = await _add_item(client, locked, "No claims")

    # The global switch overrides both the per-list flag and authentication.
    monkeypatch.setenv("ALLOW_CLAIMS", "false")
    await _login(client, "giver@example.com")
    assert (await client.post(_claim_url(item))).status_code == 403
    await _login(client, None)
    assert (await client.post(_claim_url(item))).status_code == 403

    monkeypatch.setenv("ALLOW_CLAIMS", "true")
    monkeypatch.setenv("ALLOW_PUBLIC_CLAIMS", "false")
    assert (await client.post(_claim_url(item))).status_code == 403  # anonymous
    await _login(client, "giver@example.com")
    assert (await client.post(_claim_url(item))).status_code == 200

    # With the global switch on, the per-list flag still wins.
    assert (await client.post(_claim_url(locked_item))).status_code == 403


async def test_claims_are_hidden_from_the_recipient(client):
    await register_and_login(client)
    wl = await _make_wishlist(client)
    item = await _add_item(client, wl)
    await _login(client, "giver@example.com")
    assert (await client.post(_claim_url(item))).status_code == 200

    # Other signed-in people see that it is taken, and by whom.
    await _login(client, "other@example.com")
    public_url = f"/api/v1/wishlists/public/{wl['slug']}"
    seen = (await client.get(public_url)).json()
    assert seen["is_recipient"] is False
    assert seen["items"][0]["status"] == "claimed"
    assert seen["items"][0]["claimed_by_name"] == "Owner"  # the helper's display name
    assert seen["items"][0]["claimed_by_me"] is False

    # Visitors without an account see that it is taken, but not by whom.
    await _login(client, None)
    seen = (await client.get(public_url)).json()["items"][0]
    assert seen["status"] == "claimed" and seen["claimed_by_name"] is None

    # No response to the owner may give the surprise away.
    await _login(client, "owner@example.com")
    bodies = [
        (await client.get(public_url)).json(),
        (await client.get(f"/api/v1/wishlists/{wl['id']}")).json(),
        (await client.get("/api/v1/wishlists")).json()[0],
        (await client.put(f"/api/v1/wishlists/{wl['id']}", json={"title": "New"})).json(),
    ]
    assert all(b["is_recipient"] for b in bodies)
    updated = await client.put(
        f"/api/v1/wishlists/items/{item['id']}", json={"title": "Renamed"}
    )
    for i in [b["items"][0] for b in bodies] + [updated.json()]:
        assert i["status"] == "open"
        assert i["claimed_by_name"] is None and i["claimed_by_me"] is False
        assert "claimed_by" not in i

    # Hiding the claim must not have removed it.
    await _login(client, "giver@example.com")
    mine = (await client.get(public_url)).json()["items"][0]
    assert mine["title"] == "Renamed"
    assert mine["status"] == "claimed" and mine["claimed_by_me"] is True


async def test_claim_can_be_released_and_marked_bought_only_by_claimer(client):
    await register_and_login(client)
    wl = await _make_wishlist(client)
    item = await _add_item(client, wl)
    purchase_url = f"/api/v1/wishlists/items/{item['id']}/purchase"
    await _login(client, "giver@example.com")
    await client.post(_claim_url(item))

    for email in ("other@example.com", "owner@example.com", None):
        await _login(client, email)
        assert (await client.delete(_claim_url(item))).status_code == 403
        assert (await client.post(purchase_url)).status_code == 403
    await _login(client, "other@example.com")
    assert (await client.post(_claim_url(item))).status_code == 409

    await _login(client, "giver@example.com")
    bought = await client.post(purchase_url)
    assert bought.status_code == 200 and bought.json()["status"] == "purchased"
    # Claiming again neither fails nor resets it.
    assert (await client.post(_claim_url(item))).json()["status"] == "purchased"
    assert (await client.delete(_claim_url(item))).status_code == 204

    await _login(client, "other@example.com")
    assert (await client.post(_claim_url(item))).status_code == 200


async def test_anonymous_claim_is_released_with_its_token(client):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="unlisted")
    item = await _add_item(client, wl)
    await _login(client, None)
    claim = await client.post(_claim_url(item), params={"claimer_name": "Mormor"})
    assert claim.status_code == 200
    token = claim.json()["claim_token"]

    assert (await client.delete(_claim_url(item))).status_code == 403
    wrong = {"X-Claim-Token": "wrong"}
    assert (await client.delete(_claim_url(item), headers=wrong)).status_code == 403
    right = {"X-Claim-Token": token}
    assert (await client.delete(_claim_url(item), headers=right)).status_code == 204


async def test_private_list_items_can_only_be_claimed_by_collaborators(client):
    await register_and_login(client, email="giver@example.com")
    giver_id = (await client.get("/api/v1/auth/me")).json()["id"]
    await _login(client, "owner@example.com")
    wl = await _make_wishlist(client, visibility="private")
    item = await _add_item(client, wl)

    for email in ("giver@example.com", None):
        await _login(client, email)
        assert (await client.post(_claim_url(item))).status_code == 404

    await _login(client, "owner@example.com")
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares", json={"user_id": giver_id, "can_edit": True}
    )
    await _login(client, "giver@example.com")
    assert (await client.post(_claim_url(item))).status_code == 200


async def test_list_kept_for_someone_else_shows_claims_to_its_owner(client, monkeypatch):
    monkeypatch.setenv("ENABLE_GIFT_EXCHANGE", "true")
    await register_and_login(client, email="child@example.com")
    child_id = (await client.get("/api/v1/auth/me")).json()["id"]
    await _login(client, "parent@example.com")
    wl = await _make_wishlist(client)
    person = (await client.post(
        "/api/v1/people", json={"name": "Child", "user_id": child_id}
    )).json()
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"person_id": person["id"]})
    item = await _add_item(client, wl)

    # The parent can claim and see it; the child cannot.
    assert (await client.post(_claim_url(item))).status_code == 200
    mine = (await client.get(f"/api/v1/wishlists/{wl['id']}")).json()
    assert mine["is_recipient"] is False and mine["items"][0]["status"] == "claimed"
    await _login(client, "child@example.com")
    theirs = (await client.get(f"/api/v1/wishlists/public/{wl['slug']}")).json()
    assert theirs["is_recipient"] is True and theirs["items"][0]["status"] == "open"
    assert (await client.post(_claim_url(item))).status_code == 403


def test_parse_bulk_items_extracts_titles_and_urls():
    text = """Bonanza
Tilläggspaket till settlers från catan (Inte sjöfarare)
Tv-seriespelet - http://www.spelexperten.com/sallskapsspel/festspel/tv-seriespelet.html
Hitster HITSTER | The music card game with over 100 years of hits (hitstergame.com)
"""
    items = parse_bulk_items(text)
    assert len(items) == 4
    assert items[0] == {"title": "Bonanza", "url": None}
    assert items[1] == {"title": "Tilläggspaket till settlers från catan (Inte sjöfarare)", "url": None}
    assert items[2] == {
        "title": "Tv-seriespelet",
        "url": "http://www.spelexperten.com/sallskapsspel/festspel/tv-seriespelet.html",
    }
    assert items[3] == {
        "title": "Hitster HITSTER | The music card game with over 100 years of hits (hitstergame.com)",
        "url": None,
    }


async def test_bulk_import_endpoint(client):
    await register_and_login(client)
    wl = await _make_wishlist(client)
    cat = (await client.post(f"/api/v1/wishlists/{wl['id']}/categories",
                             json={"name": "Spel", "color": "#ff0000"})).json()
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/items/bulk",
        json={
            "text": "Bonanza\nTv-seriespelet - http://www.spelexperten.com/tv-seriespelet.html",
            "category_id": cat["id"],
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["created"] == 2
    assert [i["title"] for i in data["items"]] == ["Bonanza", "Tv-seriespelet"]
    assert all(i["category_id"] == cat["id"] for i in data["items"])


async def test_public_directory_lists_only_public_lists(client):
    await register_and_login(client)
    public = await _make_wishlist(client, visibility="public")
    unlisted = await _make_wishlist(client, visibility="unlisted")
    private = await _make_wishlist(client, visibility="private")

    # Anonymous users can browse the public directory.
    await client.post("/api/v1/auth/logout")
    r = await client.get("/api/v1/wishlists/public")
    assert r.status_code == 200
    data = r.json()
    returned = {w["slug"] for w in data}
    assert public["slug"] in returned
    # Unlisted and private lists must NOT surface in the directory; they remain
    # reachable only via their direct link.
    assert unlisted["slug"] not in returned
    assert private["slug"] not in returned

    entry = next(w for w in data if w["slug"] == public["slug"])
    assert entry["visibility"] == "public"
    assert entry["item_count"] == 0
    assert entry["owner_name"]  # owner display name is exposed for public lists


async def test_public_directory_excludes_archived(client):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="public")
    await client.put(f"/api/v1/wishlists/{wl['id']}", json={"archived": True})

    await client.post("/api/v1/auth/logout")
    r = await client.get("/api/v1/wishlists/public")
    assert r.status_code == 200
    assert wl["slug"] not in {w["slug"] for w in r.json()}


async def test_public_directory_does_not_require_auth(client):
    # A brand-new client (no session) must be able to read the directory.
    r = await client.get("/api/v1/wishlists/public")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


async def test_update_own_profile(client):
    await register_and_login(client)
    before = (await client.get("/api/v1/auth/me")).json()
    assert before["full_name"] == "Owner"

    r = await client.put("/api/v1/auth/me", json={"full_name": "Renamed Me"})
    assert r.status_code == 200, r.text
    assert r.json()["full_name"] == "Renamed Me"

    me = (await client.get("/api/v1/auth/me")).json()
    assert me["full_name"] == "Renamed Me"


async def test_viewing_a_list_keeps_archived_items(client):
    await register_and_login(client)
    wl = await _make_wishlist(client, visibility="public")
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Old wish"}
    )).json()
    await client.put(
        f"/api/v1/wishlists/items/{item['id']}", json={"title": "Old wish", "archived": True}
    )

    # Every read that hides archived items must leave them in the database.
    for url in (
        f"/api/v1/wishlists/{wl['id']}",
        "/api/v1/wishlists",
        f"/api/v1/wishlists/public/{wl['slug']}",
    ):
        r = await client.get(url)
        assert r.status_code == 200
        body = r.json()[0] if isinstance(r.json(), list) else r.json()
        assert body["items"] == []

        kept = await client.get(
            f"/api/v1/wishlists/{wl['id']}", params={"include_archived": True}
        )
        assert [i["id"] for i in kept.json()["items"]] == [item["id"]], url


async def test_public_directory_never_shows_email(client):
    await client.post(
        "/api/v1/auth/register", json={"email": "noname@example.com", "password": "S3cret!!"}
    )
    await client.post(
        "/api/v1/auth/login", json={"username": "noname@example.com", "password": "S3cret!!"}
    )
    await _make_wishlist(client, visibility="public")
    r = await client.get("/api/v1/wishlists/public")
    assert r.json()[0]["owner_name"] == "noname"
    assert "@" not in r.text


async def test_lists_include_creation_time_for_sorting(client):
    await register_and_login(client)
    created = await _make_wishlist(client)
    listed = (await client.get("/api/v1/wishlists")).json()[0]
    assert created["created_at"] and listed["created_at"]


async def test_update_item_changes_only_what_is_sent(client):
    await register_and_login(client)
    wl = await _make_wishlist(client)
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Wish", "price": 10}
    )).json()
    url = f"/api/v1/wishlists/items/{item['id']}"

    # The archive buttons send nothing but this.
    archived = await client.put(url, json={"archived": True})
    assert archived.status_code == 200
    assert archived.json()["archived"] is True
    assert (archived.json()["title"], archived.json()["price"]) == ("Wish", 10)

    kept = (await client.put(url, json={"title": None, "price": None})).json()
    assert (kept["title"], kept["price"]) == ("Wish", None)


async def test_archived_items_are_not_shown_to_visitors(client):
    await register_and_login(client)
    wl = await _make_wishlist(client)
    item = (await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Old wish"}
    )).json()
    await client.put(f"/api/v1/wishlists/items/{item['id']}", json={"archived": True})
    link = f"/api/v1/wishlists/public/{wl['slug']}?include_archived=true"

    assert len((await client.get(link)).json()["items"]) == 1
    await client.post("/api/v1/auth/logout")
    assert (await client.get(link)).json()["items"] == []
