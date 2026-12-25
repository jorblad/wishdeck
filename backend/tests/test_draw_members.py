"""Changing the members of a group after the draw."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from conftest import register_and_login

GROUPS = "/api/v1/gift-exchange/groups"
YEAR = datetime.now(timezone.utc).year


@pytest.fixture(autouse=True)
def _enable(monkeypatch):
    monkeypatch.setenv("ENABLE_GIFT_EXCHANGE", "true")


async def _group(client, people, pairs, history=()):
    """A group with ``{name: family}`` and this year's pairs, e.g. ``"AB BC CA"``."""
    await register_and_login(client)
    gid = (await client.post(GROUPS, json={"name": "G"})).json()["id"]
    ids = {}
    for name, family in people.items():
        r = await client.post(f"{GROUPS}/{gid}/members", json={"name": name, "family": family})
        ids[name] = r.json()["id"]
    for year, text in ((YEAR, pairs), *history):
        r = await client.post(
            f"{GROUPS}/{gid}/assignments",
            json={
                "year": year,
                "assignments": [
                    {"giver_id": ids[g], "receiver_id": ids[r]} for g, r in text.split()
                ],
            },
        )
        assert r.status_code == 201, r.text
    return gid, ids


async def _pairs(client, gid, year=YEAR):
    rows = (await client.get(f"{GROUPS}/{gid}/assignments", params={"year": year})).json()
    return {r["giver_name"] + r["receiver_name"] for r in rows}


async def _remove(client, gid, person_id, **params):
    r = await client.delete(f"{GROUPS}/{gid}/members/{person_id}", params=params)
    assert r.status_code == 204, r.text


async def test_the_giver_takes_over_the_recipient(client):
    people = dict.fromkeys("ABCD")
    gid, ids = await _group(client, people, "AB BC CD DA", [(YEAR - 1, "AD BA CB DC")])
    await _remove(client, gid, ids["B"], update_draw=True)
    assert await _pairs(client, gid) == {"AC", "CD", "DA"}
    # Earlier years are history and stay as they were.
    assert await _pairs(client, gid, YEAR - 1) == {"AD", "BA", "CB", "DC"}


async def test_the_draw_is_only_changed_when_asked(client):
    gid, ids = await _group(client, dict.fromkeys("ABC"), "AB BC CA")
    await _remove(client, gid, ids["B"])
    assert await _pairs(client, gid) == {"AB", "BC", "CA"}


@pytest.mark.parametrize(
    ("people", "pairs", "history", "left"),
    [
        # B's recipient is A, who cannot give to themselves.
        (dict.fromkeys("ABCD"), "AB BA CD DC", [], {"CD", "DC"}),
        # A and C are in the same family.
        ({"A": "X", "B": "Y", "C": "X"}, "AB BC CA", [], {"CA"}),
        # A gave to C last year.
        (dict.fromkeys("ABC"), "AB BC CA", [(YEAR - 1, "AC")], {"CA"}),
    ],
)
async def test_the_giver_is_left_without_a_recipient_if_the_rules_forbid_it(
    client, people, pairs, history, left
):
    gid, ids = await _group(client, people, pairs, history)
    await _remove(client, gid, ids["B"], update_draw=True)
    assert await _pairs(client, gid) == left
