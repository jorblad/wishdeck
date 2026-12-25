from __future__ import annotations

import itertools
import random
import time

from app.services.gift_exchange import compute_draw


def _ids(participants):
    return {p["id"] for p in participants}


def test_basic_derangement_is_a_bijection_with_no_self():
    participants = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    result = compute_draw(participants, rng=random.Random(1))
    assert result is not None
    # bijection
    assert set(result.keys()) == _ids(participants)
    assert set(result.values()) == _ids(participants)
    # no one gives to themselves
    assert all(g != r for g, r in result.items())


def test_family_members_are_never_paired():
    participants = [
        {"id": "a", "family": "X"},
        {"id": "b", "family": "X"},   # sibling of a
        {"id": "c", "family": "Y"},   # cousin
        {"id": "d", "family": "Y"},   # cousin
    ]
    result = compute_draw(participants, rng=random.Random(2))
    assert result is not None
    # no same-family pair in either direction
    fam = {p["id"]: p["family"] for p in participants}
    for giver, receiver in result.items():
        assert fam[giver] != fam[receiver]


def test_single_family_is_unsolvable():
    participants = [
        {"id": "a", "family": "X"},
        {"id": "b", "family": "X"},
        {"id": "c", "family": "X"},
    ]
    assert compute_draw(participants, rng=random.Random(3)) is None


def test_history_pairs_are_avoided():
    participants = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    # last year a -> b; this year that pair must not repeat
    previous = [("a", "b")]
    result = compute_draw(participants, previous_pairs=previous, rng=random.Random(4))
    assert result is not None
    assert result["a"] != "b"
    # still a valid derangement
    assert set(result.keys()) == _ids(participants)
    assert set(result.values()) == _ids(participants)


def test_history_can_make_small_group_unsolvable():
    # Only two participants; if last year already paired them, no new pair exists.
    participants = [{"id": "a"}, {"id": "b"}]
    previous = [("a", "b")]
    assert compute_draw(participants, previous_pairs=previous, rng=random.Random(5)) is None


def test_result_is_stable_for_fixed_seed():
    participants = [{"id": str(i)} for i in range(8)]
    r1 = compute_draw(participants, rng=random.Random(42))
    r2 = compute_draw(participants, rng=random.Random(42))
    assert r1 == r2


def _families(**sizes):
    return [
        {"id": f"{family}{i}", "family": family}
        for family, size in sizes.items()
        for i in range(size)
    ]


def test_impossible_draw_is_rejected_quickly():
    # 16 of 30 people share a family, so there are too few receivers for them.
    # Trying every combination would take practically forever.
    start = time.monotonic()
    assert compute_draw(_families(a=16, b=7, c=7)) is None
    assert time.monotonic() - start < 1


def test_tight_draws_are_always_solved():
    # Half the group in one family is the tightest case that still works.
    people = _families(a=5, b=3, c=2)
    family = {p["id"]: p["family"] for p in people}
    results = set()
    for seed in range(200):
        mapping = compute_draw(people, rng=random.Random(seed))
        assert mapping is not None
        assert set(mapping) == set(mapping.values()) == set(family)
        assert all(family[g] != family[r] for g, r in mapping.items())
        results.add(tuple(sorted(mapping.items())))
    assert len(results) > 50  # still random


def test_agrees_with_exhaustive_search_on_small_groups():
    rng = random.Random(1)
    for _ in range(300):
        ids = [str(i) for i in range(rng.randint(2, 5))]
        people = [{"id": i, "family": rng.choice(["a", "b", None])} for i in ids]
        family = {p["id"]: p["family"] for p in people}
        previous = {(g, r) for g in ids for r in ids if rng.random() < 0.3}

        def valid(g, r):
            same = family[g] is not None and family[g] == family[r]
            return g != r and not same and (g, r) not in previous

        possible = any(
            all(valid(g, r) for g, r in zip(ids, receivers))
            for receivers in itertools.permutations(ids)
        )
        mapping = compute_draw(people, previous, rng)
        assert (mapping is not None) == possible
        if mapping:
            assert all(valid(g, r) for g, r in mapping.items())
