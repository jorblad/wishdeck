"""Upgrades of a database that already holds data, on SQLite."""
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _upgrade(db: Path, revision: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", revision],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{db}"},
        check=True,
        capture_output=True,
    )


def _run(db: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(db)) as con, con:
        return con.execute(sql).fetchall()


def test_upgrade_keeps_existing_draws_secret(tmp_path):
    db = tmp_path / "old.db"
    _upgrade(db, "0008")
    _run(db, "INSERT INTO gift_groups (id, name, owner_id) VALUES ('g', 'Family', 'u')")

    _upgrade(db, "head")

    # 0 is false. The text 'false' would read as true and show the draw to everyone.
    assert _run(db, "SELECT show_assignments FROM gift_groups") == [(0,)]


def test_upgrade_keeps_a_group_that_shows_its_draw(tmp_path):
    db = tmp_path / "old.db"
    _upgrade(db, "0011")
    _run(
        db,
        "INSERT INTO gift_groups (id, name, owner_id, show_assignments) "
        "VALUES ('g', 'Family', 'u', 1)",
    )

    _upgrade(db, "head")

    assert _run(db, "SELECT show_assignments FROM gift_groups") == [(1,)]


def test_upgrade_does_not_archive_old_items(tmp_path):
    db = tmp_path / "old.db"
    _upgrade(db, "0001")
    _run(
        db,
        "INSERT INTO wish_items (id, wishlist_id, title, status) "
        "VALUES ('i', 'w', 'Book', 'OPEN')",
    )

    _upgrade(db, "head")

    assert _run(db, "SELECT archived FROM wish_items") == [(0,)]
