"""Extend projects table with installation details, progress, and unique quotation constraint

Revision ID: 0006_projects_extensions
Revises: 0005_quotations_and_versions
Create Date: 2026-12-19 23:50:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_projects_extensions"
down_revision: Union[str, Sequence[str], None] = "0005_quotations_and_versions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("site_location", sa.String(length=150), nullable=False, server_default=""),
    )
    op.add_column(
        "projects",
        sa.Column("installation_address", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "projects",
        sa.Column("progress_percentage", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "projects",
        sa.Column(
            "net_metering_status",
            sa.String(length=64),
            nullable=False,
            server_default="Pending",
        ),
    )
    op.add_column(
        "projects",
        sa.Column("actual_completion_date", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "uq_projects_quotation_id",
        "projects",
        ["quotation_id"],
        unique=True,
        postgresql_where=sa.text("quotation_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_projects_quotation_id", table_name="projects")
    op.drop_column("projects", "actual_completion_date")
    op.drop_column("projects", "net_metering_status")
    op.drop_column("projects", "progress_percentage")
    op.drop_column("projects", "installation_address")
    op.drop_column("projects", "site_location")
