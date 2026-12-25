"""Add removed to wish_items.

An item that is deleted while somebody has claimed it is kept, so that the giver
finds out.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("wish_items") as batch:
        batch.add_column(
            sa.Column("removed", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    op.execute("DELETE FROM wish_items WHERE removed")
    with op.batch_alter_table("wish_items") as batch:
        batch.drop_column("removed")


__all__ = ["revision", "down_revision"]
