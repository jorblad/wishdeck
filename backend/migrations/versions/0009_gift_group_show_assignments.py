"""Add show_assignments to gift_groups.

Lets the organizer choose whether members can see the full list of who gives to
whom. Existing groups keep it off, so their draws stay secret.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gift_groups",
        sa.Column("show_assignments", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("gift_groups", "show_assignments")
