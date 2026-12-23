"""Add is_active soft-deactivation flag on customers

Revision ID: 0010_customer_is_active
Revises: 0009_razorpay_and_cloudinary
Create Date: 2026-12-20 23:58:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0010_customer_is_active"
down_revision: Union[str, Sequence[str], None] = "0009_razorpay_and_cloudinary"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.create_index(
        "ix_customers_company_active",
        "customers",
        ["company_id", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_customers_company_active", table_name="customers")
    op.drop_column("customers", "is_active")
