"""Extend payments with receipt/refund fields and notifications with entity references

Revision ID: 0008_payments_and_notifications_ext
Revises: 0007_project_updates
Create Date: 2026-12-20 00:25:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_payments_notif_ext"
down_revision: Union[str, Sequence[str], None] = "0007_project_updates"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column("receipt_number", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column("refund_reason", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "payments",
        sa.Column("refunded_amount", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_payments_receipt_number", "payments", ["receipt_number"])

    op.add_column(
        "notifications",
        sa.Column("entity_type", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "notifications",
        sa.Column("entity_id", sa.String(length=64), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("notifications", "entity_id")
    op.drop_column("notifications", "entity_type")

    op.drop_index("ix_payments_receipt_number", table_name="payments")
    op.drop_column("payments", "refunded_amount")
    op.drop_column("payments", "refund_reason")
    op.drop_column("payments", "receipt_number")
