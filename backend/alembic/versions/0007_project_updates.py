"""Create project_updates table for Module 6

Revision ID: 0007_project_updates
Revises: 0006_projects_extensions
Create Date: 2026-12-20 00:05:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_project_updates"
down_revision: Union[str, Sequence[str], None] = "0006_projects_extensions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_updates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(length=64),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            sa.String(length=64),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("update_date", sa.String(length=32), nullable=False),
        sa.Column(
            "attachments",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
        sa.Column(
            "created_by_user_id",
            sa.String(length=64),
            sa.ForeignKey("company_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_project_updates_company_id", "project_updates", ["company_id"])
    op.create_index("ix_project_updates_project_id", "project_updates", ["project_id"])
    op.create_index("ix_project_updates_customer_id", "project_updates", ["customer_id"])


def downgrade() -> None:
    op.drop_index("ix_project_updates_customer_id", table_name="project_updates")
    op.drop_index("ix_project_updates_project_id", table_name="project_updates")
    op.drop_index("ix_project_updates_company_id", table_name="project_updates")
    op.drop_table("project_updates")
