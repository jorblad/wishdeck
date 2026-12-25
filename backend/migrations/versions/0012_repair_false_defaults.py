"""Repair booleans that SQLite stored as the text 'false'.

Migrations 0002 and 0009 gave their new column the default ``"false"``. SQLite
keeps that as text, and any text reads as true. Every existing gift group would
then show its secret draw to all members, and every item from before 0002 would
count as archived. Values set in the app are real booleans and stay as they are.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # PostgreSQL turns the default into a real boolean, so nothing is wrong there.
    if op.get_bind().dialect.name != "sqlite":
        return
    op.execute("UPDATE gift_groups SET show_assignments = 0 WHERE show_assignments = 'false'")
    op.execute("UPDATE wish_items SET archived = 0 WHERE archived = 'false'")


def downgrade() -> None:
    """Nothing to undo: the old values were wrong."""


__all__ = ["revision", "down_revision"]
