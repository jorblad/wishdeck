from __future__ import annotations

import random
from typing import Iterable, Optional, Sequence


def compute_draw(
    participants: Sequence[dict],
    previous_pairs: Optional[Iterable[tuple[str, str]]] = None,
    rng: Optional[random.Random] = None,
) -> Optional[dict[str, str]]:
    """Compute a Secret-Santa assignment (a 1:1 derangement) for ``participants``.

    Constraints:
      * A participant never gives to themselves.
      * Two participants that share a non-null ``family`` are never paired
        (in either direction) — e.g. siblings are excluded, cousins (different
        families) are allowed.
      * Any ``(giver, receiver)`` pair present in ``previous_pairs`` (last year's
        draw) is avoided.

    ``participants`` is a sequence of dicts with at least ``id`` and optionally
    ``family``. Returns a mapping ``{giver_id: receiver_id}`` or ``None`` when no
    valid assignment exists under the constraints.
    """
    rng = rng or random.Random()
    ids = [p["id"] for p in participants]
    family = {p["id"]: p.get("family") for p in participants}
    prev = {(g, r) for g, r in (previous_pairs or [])}

    # Pre-compute allowed receivers per giver and bail out early if anyone has
    # none (e.g. a single family covering everyone).
    allowed: dict[str, list[str]] = {}
    for g in ids:
        allowed[g] = [
            r
            for r in ids
            if r != g
            and not _same_family(family[g], family[r])
            and (g, r) not in prev
        ]
        if not allowed[g]:
            return None

    # Bipartite matching with augmenting paths (Kuhn's algorithm). It always ends
    # in polynomial time, also when no assignment exists; plain backtracking can
    # run for minutes then, and would block the whole server meanwhile. Random
    # order of givers and receivers makes the result random.
    order = ids[:]
    rng.shuffle(order)
    for receivers in allowed.values():
        rng.shuffle(receivers)

    giver_of: dict[str, str] = {}

    def place(giver: str, tried: set[str]) -> bool:
        """Give ``giver`` a receiver, moving earlier givers if that is needed."""
        for receiver in allowed[giver]:
            if receiver in tried:
                continue
            tried.add(receiver)
            if receiver not in giver_of or place(giver_of[receiver], tried):
                giver_of[receiver] = giver
                return True
        return False

    for giver in order:
        if not place(giver, set()):
            return None
    return {giver: receiver for receiver, giver in giver_of.items()}


def _same_family(a: Optional[str], b: Optional[str]) -> bool:
    if not a or not b:
        return False
    return a == b


__all__ = ["compute_draw"]
