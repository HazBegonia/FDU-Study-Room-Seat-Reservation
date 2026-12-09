"""enforce one pending registration per username

Revision ID: d0005
Revises: d0004
Create Date: 2026-12-02

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d0005"
down_revision: str | None = "d0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "registration_requests",
        sa.Column(
            "pending_username",
            sa.String(length=64),
            sa.Computed(
                "CASE WHEN status = 'PENDING' THEN username ELSE NULL END",
                persisted=False,
            ),
            nullable=True,
        ),
    )
    op.create_index(
        "uq_registration_pending_username",
        "registration_requests",
        ["pending_username"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_registration_pending_username", table_name="registration_requests")
    op.drop_column("registration_requests", "pending_username")