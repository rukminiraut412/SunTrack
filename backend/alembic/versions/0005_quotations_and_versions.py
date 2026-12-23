"""Extend quotations with line items, taxes, numbers, and quotation_versions table

Revision ID: 0005_quotations_and_versions
Revises: 0004_site_visits
Create Date: 2026-12-19 23:35:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_quotations_and_versions"
down_revision: Union[str, Sequence[str], None] = "0004_site_visits"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "quotations",
        sa.Column("quotation_number", sa.String(length=64), nullable=True),
    )
    op.execute(
        "UPDATE quotations SET quotation_number = id WHERE quotation_number IS NULL"
    )
    op.alter_column("quotations", "quotation_number", nullable=False)
    op.create_index(
        "ix_quotations_quotation_number",
        "quotations",
        ["quotation_number"],
        unique=True,
    )

    op.add_column(
        "quotations",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "quotations",
        sa.Column(
            "line_items",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
    )
    op.add_column(
        "quotations",
        sa.Column("subtotal", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "quotations",
        sa.Column("tax_rate", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "quotations",
        sa.Column("tax_amount", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "quotations",
        sa.Column("terms", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "quotations",
        sa.Column("valid_until", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "quotations",
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "quotations",
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "quotations",
        sa.Column(
            "customer_response_note",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
    )

    op.create_table(
        "quotation_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(length=64),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "quotation_id",
            sa.String(length=64),
            sa.ForeignKey("quotations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "snapshot",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.Column("change_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_quotation_versions_company_id", "quotation_versions", ["company_id"]
    )
    op.create_index(
        "ix_quotation_versions_quotation_id", "quotation_versions", ["quotation_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_quotation_versions_quotation_id", table_name="quotation_versions")
    op.drop_index("ix_quotation_versions_company_id", table_name="quotation_versions")
    op.drop_table("quotation_versions")

    op.drop_column("quotations", "customer_response_note")
    op.drop_column("quotations", "responded_at")
    op.drop_column("quotations", "sent_at")
    op.drop_column("quotations", "valid_until")
    op.drop_column("quotations", "terms")
    op.drop_column("quotations", "tax_amount")
    op.drop_column("quotations", "tax_rate")
    op.drop_column("quotations", "subtotal")
    op.drop_column("quotations", "line_items")
    op.drop_column("quotations", "version")
    op.drop_index("ix_quotations_quotation_number", table_name="quotations")
    op.drop_column("quotations", "quotation_number")
