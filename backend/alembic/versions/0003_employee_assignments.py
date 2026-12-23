"""Add employee assignment columns on enquiries and projects

Revision ID: 0003_employee_assignments
Revises: 0002_add_company_is_active
Create Date: 2026-12-19 23:05:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_employee_assignments"
down_revision: Union[str, Sequence[str], None] = "0002_add_company_is_active"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "enquiries",
        sa.Column(
            "assigned_employee_id",
            sa.String(length=64),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_enquiries_assigned_employee_id",
        "enquiries",
        ["assigned_employee_id"],
    )

    op.add_column(
        "projects",
        sa.Column(
            "assigned_employee_id",
            sa.String(length=64),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "projects",
        sa.Column(
            "assigned_employee_ids",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
    )
    op.create_index(
        "ix_projects_assigned_employee_id",
        "projects",
        ["assigned_employee_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_projects_assigned_employee_id", table_name="projects")
    op.drop_column("projects", "assigned_employee_ids")
    op.drop_column("projects", "assigned_employee_id")

    op.drop_index("ix_enquiries_assigned_employee_id", table_name="enquiries")
    op.drop_column("enquiries", "assigned_employee_id")
