"""Slow down password guessing: a short pause after many failed logins.

Kept in memory, because the API runs as one process. A restart clears it.
"""
from __future__ import annotations

import time

MAX_FAILURES = 10
WINDOW_SECONDS = 5 * 60
_MAX_TRACKED = 10_000

_failures: dict[str, list[float]] = {}


def _recent(email: str) -> list[float]:
    cutoff = time.monotonic() - WINDOW_SECONDS
    recent = [t for t in _failures.get(email, []) if t > cutoff]
    if recent:
        _failures[email] = recent
    else:
        _failures.pop(email, None)
    return recent


def is_blocked(email: str) -> bool:
    return len(_recent(email)) >= MAX_FAILURES


def record_failure(email: str) -> None:
    if email not in _failures and len(_failures) >= _MAX_TRACKED:
        _failures.pop(next(iter(_failures)))  # oldest entry; keeps memory bounded
    _failures.setdefault(email, []).append(time.monotonic())


def clear(email: str) -> None:
    _failures.pop(email, None)


__all__ = ["is_blocked", "record_failure", "clear", "MAX_FAILURES", "WINDOW_SECONDS"]
