"""Add is_active to companies and enquiry status index

Revision ID: 0002_add_company_is_active
Revises: 0001_initial_schema
Create Date: 2026-12-19 22:35:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_add_company_is_active"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "companies",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.create_index(
        "ix_enquiries_company_status",
        "enquiries",
        ["company_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_enquiries_company_status", table_name="enquiries")
    op.drop_column("companies", "is_active")
