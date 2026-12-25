"""Add created_by to persons.

Only an admin, the linked user or whoever added a person may change them.
Existing people get the organizer of the first group they were added to.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("persons") as batch:
        batch.add_column(sa.Column("created_by", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_persons_created_by", "users", ["created_by"], ["id"], ondelete="SET NULL"
        )
    op.execute(
        """
        UPDATE persons SET created_by = (
            SELECT g.owner_id
            FROM gift_group_memberships m
            JOIN gift_groups g ON g.id = m.group_id
            WHERE m.person_id = persons.id
            ORDER BY m.created_at, m.id
            LIMIT 1
        )
        """
    )


def downgrade() -> None:
    with op.batch_alter_table("persons") as batch:
        batch.drop_constraint("fk_persons_created_by", type_="foreignkey")
        batch.drop_column("created_by")


__all__ = ["revision", "down_revision"]
