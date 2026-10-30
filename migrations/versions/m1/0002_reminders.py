"""add reminder markers

Revision ID: m0002
Revises: m0001
Create Date: 2026-10-30

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "m0002"
down_revision: str | None = "m0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bookings", sa.Column("reminded_before_at", sa.DateTime(), nullable=True))
    op.add_column("bookings", sa.Column("reminded_after_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("bookings", "reminded_after_at")
    op.drop_column("bookings", "reminded_before_at")
