"""Add logins_valid_from to users.

Changing the password ends the logins from before it. Existing accounts have no
value, so nobody is logged out by the upgrade.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-27 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("logins_valid_from", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("logins_valid_from")


__all__ = ["revision", "down_revision"]
