"""Create site_visits table for Module 3

Revision ID: 0004_site_visits
Revises: 0003_employee_assignments
Create Date: 2026-12-19 23:20:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_site_visits"
down_revision: Union[str, Sequence[str], None] = "0003_employee_assignments"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "site_visits",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(length=64),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            sa.String(length=64),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "enquiry_id",
            sa.String(length=64),
            sa.ForeignKey("enquiries.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_employee_id",
            sa.String(length=64),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("visit_date", sa.String(length=32), nullable=False),
        sa.Column("visit_time", sa.String(length=64), nullable=False),
        sa.Column("location", sa.String(length=150), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="Scheduled"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("outcome_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("cancellation_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("history", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_site_visits_company_id", "site_visits", ["company_id"])
    op.create_index("ix_site_visits_customer_id", "site_visits", ["customer_id"])
    op.create_index("ix_site_visits_enquiry_id", "site_visits", ["enquiry_id"])
    op.create_index(
        "ix_site_visits_assigned_employee_id",
        "site_visits",
        ["assigned_employee_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_site_visits_assigned_employee_id", table_name="site_visits")
    op.drop_index("ix_site_visits_enquiry_id", table_name="site_visits")
    op.drop_index("ix_site_visits_customer_id", table_name="site_visits")
    op.drop_index("ix_site_visits_company_id", table_name="site_visits")
    op.drop_table("site_visits")
