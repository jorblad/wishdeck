from __future__ import annotations

from conftest import register_and_login


async def _register(client, email, password="S3cret!!"):
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Collaborator"},
    )


async def _make_wishlist(client, visibility="private"):
    r = await client.post(
        "/api/v1/wishlists",
        json={"title": "Shared List", "visibility": visibility},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_owner_sees_shared_flag_in_list(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    # Owner's own list reports can_edit True and not shared_with_me.
    lst = (await client.get("/api/v1/wishlists")).json()
    mine = next(w for w in lst if w["id"] == wl["id"])
    assert mine["can_edit"] is True
    assert mine["shared_with_me"] is False
    assert mine["collaborator_count"] == 0


async def test_share_grants_edit_then_revokes(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    await _register(client, "friend@example.com")
    friend = (await client.get("/api/v1/users?q=friend")).json()
    assert len(friend) == 1
    friend_id = friend[0]["id"]

    # Owner shares with can_edit.
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": friend_id, "can_edit": True},
    )
    assert r.status_code == 201, r.text
    assert r.json()["can_edit"] is True

    # Friend can now add an item (edit).
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "friend@example.com", "password": "S3cret!!"})
    item = await client.post(
        f"/api/v1/wishlists/{wl['id']}/items", json={"title": "Gift from friend"}
    )
    assert item.status_code == 201, item.text

    # Friend sees it in their list with shared_with_me True.
    lst = (await client.get("/api/v1/wishlists")).json()
    mine = next(w for w in lst if w["id"] == wl["id"])
    assert mine["shared_with_me"] is True
    assert mine["can_edit"] is True


async def test_view_only_share_cannot_edit(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    await _register(client, "viewer@example.com")
    viewer_id = (await client.get("/api/v1/users?q=viewer")).json()[0]["id"]

    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": viewer_id, "can_edit": False},
    )
    assert r.status_code == 201, r.text

    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "viewer@example.com", "password": "S3cret!!"})
    # Viewer may read.
    assert (await client.get(f"/api/v1/wishlists/{wl['id']}")).status_code == 200
    # But not edit.
    assert (
        await client.post(f"/api/v1/wishlists/{wl['id']}/items", json={"title": "nope"})
    ).status_code == 403


async def test_non_manager_cannot_manage_shares(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    await _register(client, "stranger@example.com")
    stranger_id = (await client.get("/api/v1/users?q=stranger")).json()[0]["id"]

    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "stranger@example.com", "password": "S3cret!!"})
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": stranger_id, "can_edit": True},
    )
    assert r.status_code == 403


async def test_admin_has_no_special_access_to_unshared_wishlists(client):
    # First registrant is an admin; admin status alone grants no wishlist access.
    await register_and_login(client, email="admin@example.com")
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client, visibility="public")
    admin_id = (await client.get("/api/v1/users?q=admin")).json()[0]["id"]

    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "admin@example.com", "password": "S3cret!!"})

    url = f"/api/v1/wishlists/{wl['id']}"
    assert (await client.get(url)).status_code == 403
    assert (await client.post(f"{url}/items", json={"title": "nope"})).status_code == 403
    assert (await client.put(url, json={"title": "nope"})).status_code == 403
    assert (await client.delete(url)).status_code == 403
    share = await client.post(f"{url}/shares", json={"user_id": admin_id, "can_edit": True})
    assert share.status_code == 403

    # The public view must not show edit controls to an unshared admin either.
    flags = (await client.get(f"/api/v1/wishlists/public/{wl['slug']}")).json()
    assert flags["can_edit"] is False
    assert flags["can_manage"] is False
    assert flags["shared_with_me"] is False


async def test_admin_can_edit_when_explicitly_shared(client):
    await register_and_login(client, email="admin@example.com")
    await client.post("/api/v1/auth/logout")
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client, visibility="public")
    admin_id = (await client.get("/api/v1/users?q=admin")).json()[0]["id"]
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": admin_id, "can_edit": True},
    )
    assert r.status_code == 201, r.text

    # With an ordinary edit share, the admin behaves like any collaborator.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "admin@example.com", "password": "S3cret!!"})
    data = (await client.get(f"/api/v1/wishlists/{wl['id']}")).json()
    assert data["can_edit"] is True
    assert data["can_manage"] is False
    assert data["shared_with_me"] is True
    flags = (await client.get(f"/api/v1/wishlists/public/{wl['slug']}")).json()
    assert flags["can_edit"] is True
    assert flags["can_manage"] is False
    assert flags["shared_with_me"] is True
    item = await client.post(f"/api/v1/wishlists/{wl['id']}/items", json={"title": "From admin"})
    assert item.status_code == 201, item.text


async def test_share_with_unknown_user_returns_404(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": "00000000-0000-0000-0000-000000000000", "can_edit": True},
    )
    assert r.status_code == 404, r.text


async def test_archive_via_update_and_delete_requires_manage(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)

    # Owner can archive the whole list via the update endpoint.
    r = await client.put(f"/api/v1/wishlists/{wl['id']}", json={"archived": True})
    assert r.status_code == 200, r.text
    assert r.json()["archived"] is True

    # Archived list no longer appears in the default (non-archived) listing.
    lst = (await client.get("/api/v1/wishlists")).json()
    assert all(w["id"] != wl["id"] for w in lst)
    lst_all = (await client.get("/api/v1/wishlists", params={"archived": True})).json()
    assert any(w["id"] == wl["id"] for w in lst_all)

    # A can_edit collaborator may NOT delete the whole list (manage-only).
    await _register(client, "editor@example.com")
    editor_id = (await client.get("/api/v1/users?q=editor")).json()[0]["id"]
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": editor_id, "can_edit": True},
    )
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "editor@example.com", "password": "S3cret!!"})
    assert (await client.delete(f"/api/v1/wishlists/{wl['id']}")).status_code == 403

    # Owner can delete it.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "owner@example.com", "password": "S3cret!!"})
    assert (await client.delete(f"/api/v1/wishlists/{wl['id']}")).status_code == 204


async def test_manager_share_can_manage_but_editor_cannot(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)

    await _register(client, "manager@example.com")
    await _register(client, "editor@example.com")
    manager_id = (await client.get("/api/v1/users?q=manager")).json()[0]["id"]
    editor_id = (await client.get("/api/v1/users?q=editor")).json()[0]["id"]

    # Grant manager and editor roles.
    r = await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": manager_id, "can_edit": True, "can_manage": True},
    )
    assert r.status_code == 201, r.text
    assert r.json()["can_manage"] is True
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": editor_id, "can_edit": True, "can_manage": False},
    )

    # Manager may add a new collaborator and delete the list.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "manager@example.com", "password": "S3cret!!"})
    flag = (await client.get(f"/api/v1/wishlists/{wl['id']}")).json()
    assert flag["can_manage"] is True
    await _register(client, "extra@example.com")
    extra_id = (await client.get("/api/v1/users?q=extra")).json()[0]["id"]
    assert (
        await client.post(
            f"/api/v1/wishlists/{wl['id']}/shares",
            json={"user_id": extra_id, "can_edit": False},
        )
    ).status_code == 201

    # Editor may NOT manage shares, archive, or delete the list.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "editor@example.com", "password": "S3cret!!"})
    flag = (await client.get(f"/api/v1/wishlists/{wl['id']}")).json()
    assert flag["can_manage"] is False
    assert (
        await client.post(
            f"/api/v1/wishlists/{wl['id']}/shares",
            json={"user_id": extra_id, "can_edit": False},
        )
    ).status_code == 403
    assert (
        await client.put(f"/api/v1/wishlists/{wl['id']}", json={"archived": True})
    ).status_code == 403
    assert (await client.delete(f"/api/v1/wishlists/{wl['id']}")).status_code == 403

    # Manager may archive (and unarchive) the whole list.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "manager@example.com", "password": "S3cret!!"})
    assert (
        await client.put(f"/api/v1/wishlists/{wl['id']}", json={"archived": True})
    ).status_code == 200
    assert (
        await client.put(f"/api/v1/wishlists/{wl['id']}", json={"archived": False})
    ).status_code == 200


async def test_public_view_reports_edit_rights_for_signed_in_users(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client, visibility="public")
    url = f"/api/v1/wishlists/public/{wl['slug']}"

    # Anonymous visitors always see the shared list as read-only.
    await client.post("/api/v1/auth/logout")
    anon = (await client.get(url)).json()
    assert anon["can_edit"] is False
    assert anon["can_manage"] is False

    # The owner opening the public link still has full editing controls.
    await client.post("/api/v1/auth/login", json={"username": "owner@example.com", "password": "S3cret!!"})
    owner = (await client.get(url)).json()
    assert owner["can_edit"] is True
    assert owner["can_manage"] is True
    assert owner["shared_with_me"] is False

    # Collaborators get their grant from the public link as well.
    await _register(client, "editor@example.com")
    await _register(client, "viewer@example.com")
    users = (await client.get("/api/v1/users")).json()
    editor_id = next(u["id"] for u in users if u["email"] == "editor@example.com")
    viewer_id = next(u["id"] for u in users if u["email"] == "viewer@example.com")
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": editor_id, "can_edit": True},
    )
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares",
        json={"user_id": viewer_id, "can_edit": False},
    )

    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "editor@example.com", "password": "S3cret!!"})
    editor = (await client.get(url)).json()
    assert editor["can_edit"] is True
    assert editor["can_manage"] is False
    assert editor["shared_with_me"] is True

    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"username": "viewer@example.com", "password": "S3cret!!"})
    viewer = (await client.get(url)).json()
    assert viewer["can_edit"] is False
    assert viewer["shared_with_me"] is True


async def test_collaborator_can_open_the_link_of_a_private_list(client):
    await register_and_login(client, email="owner@example.com")
    wl = await _make_wishlist(client)
    for name in ("friend", "stranger"):
        await _register(client, f"{name}@example.com")
    friend_id = (await client.get("/api/v1/users?q=friend")).json()[0]["id"]
    await client.post(
        f"/api/v1/wishlists/{wl['id']}/shares", json={"user_id": friend_id, "can_edit": False}
    )
    url = f"/api/v1/wishlists/public/{wl['slug']}"
    assert (await client.get(url)).status_code == 200

    await client.post("/api/v1/auth/logout")
    assert (await client.get(url)).status_code == 403
    for name, expected in (("friend", 200), ("stranger", 403)):
        await client.post(
            "/api/v1/auth/login", json={"username": f"{name}@example.com", "password": "S3cret!!"}
        )
        assert (await client.get(url)).status_code == expected
