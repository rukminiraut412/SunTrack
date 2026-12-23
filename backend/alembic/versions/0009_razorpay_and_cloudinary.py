"""Add multi-tenant Razorpay credentials, orders, webhook idempotency, and media_assets table

Revision ID: 0009_razorpay_and_cloudinary
Revises: 0008_payments_notif_ext
Create Date: 2026-12-20 14:40:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_razorpay_and_cloudinary"
down_revision: Union[str, Sequence[str], None] = "0008_payments_notif_ext"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Company-specific Razorpay credentials on company_payment_settings
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_mode", sa.String(length=16), nullable=False, server_default="test"),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_test_key_id", sa.String(length=120), nullable=False, server_default=""),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_test_key_secret_enc", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_test_webhook_secret_enc", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_live_key_id", sa.String(length=120), nullable=False, server_default=""),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_live_key_secret_enc", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "company_payment_settings",
        sa.Column("razorpay_live_webhook_secret_enc", sa.Text(), nullable=False, server_default=""),
    )

    # 2. Gateway tracking columns + partial unique guard on payment_transactions
    op.add_column(
        "payment_transactions",
        sa.Column("gateway_order_id", sa.String(length=120), nullable=False, server_default=""),
    )
    op.add_column(
        "payment_transactions",
        sa.Column("gateway_payment_id", sa.String(length=120), nullable=False, server_default=""),
    )
    op.create_index(
        "uq_payment_tx_verified_gateway_payment_id",
        "payment_transactions",
        ["gateway_payment_id"],
        unique=True,
        postgresql_where=sa.text(
            "gateway_payment_id <> '' AND verification_status = 'Verified'"
        ),
    )

    # 3. Server-side Razorpay orders
    op.create_table(
        "razorpay_orders",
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
            "payment_id",
            sa.String(length=64),
            sa.ForeignKey("payments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("razorpay_order_id", sa.String(length=120), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(length=120), nullable=True),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=16), nullable=False, server_default="INR"),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="test"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="created"),
        sa.Column("receipt", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_razorpay_orders_company_id", "razorpay_orders", ["company_id"])
    op.create_index("ix_razorpay_orders_customer_id", "razorpay_orders", ["customer_id"])
    op.create_index("ix_razorpay_orders_payment_id", "razorpay_orders", ["payment_id"])
    op.create_index("ix_razorpay_orders_razorpay_order_id", "razorpay_orders", ["razorpay_order_id"], unique=True)
    op.create_index("ix_razorpay_orders_razorpay_payment_id", "razorpay_orders", ["razorpay_payment_id"])

    # 4. Razorpay webhook idempotency ledger
    op.create_table(
        "razorpay_webhook_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(length=64),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("event_key", sa.String(length=180), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("razorpay_order_id", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("razorpay_payment_id", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("payload_summary", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_razorpay_webhook_events_company_id", "razorpay_webhook_events", ["company_id"])
    op.create_index("ix_razorpay_webhook_events_event_key", "razorpay_webhook_events", ["event_key"], unique=True)
    op.create_index("ix_razorpay_webhook_events_razorpay_order_id", "razorpay_webhook_events", ["razorpay_order_id"])
    op.create_index("ix_razorpay_webhook_events_razorpay_payment_id", "razorpay_webhook_events", ["razorpay_payment_id"])

    # 5. Cloudinary / upload media_assets metadata table
    op.create_table(
        "media_assets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(length=64),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("storage_provider", sa.String(length=32), nullable=False, server_default="cloudinary"),
        sa.Column("public_id", sa.String(length=255), nullable=False),
        sa.Column("resource_type", sa.String(length=32), nullable=False, server_default="image"),
        sa.Column("delivery_type", sa.String(length=32), nullable=False, server_default="authenticated"),
        sa.Column("file_format", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("bytes_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mime_type", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("secure_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("access_url", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_media_assets_company_id", "media_assets", ["company_id"])
    op.create_index("ix_media_assets_category", "media_assets", ["category"])
    op.create_index("ix_media_assets_public_id", "media_assets", ["public_id"], unique=True)
    op.create_index("ix_media_assets_access_url", "media_assets", ["access_url"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_media_assets_access_url", table_name="media_assets")
    op.drop_index("ix_media_assets_public_id", table_name="media_assets")
    op.drop_index("ix_media_assets_category", table_name="media_assets")
    op.drop_index("ix_media_assets_company_id", table_name="media_assets")
    op.drop_table("media_assets")

    op.drop_index("ix_razorpay_webhook_events_razorpay_payment_id", table_name="razorpay_webhook_events")
    op.drop_index("ix_razorpay_webhook_events_razorpay_order_id", table_name="razorpay_webhook_events")
    op.drop_index("ix_razorpay_webhook_events_event_key", table_name="razorpay_webhook_events")
    op.drop_index("ix_razorpay_webhook_events_company_id", table_name="razorpay_webhook_events")
    op.drop_table("razorpay_webhook_events")

    op.drop_index("ix_razorpay_orders_razorpay_payment_id", table_name="razorpay_orders")
    op.drop_index("ix_razorpay_orders_razorpay_order_id", table_name="razorpay_orders")
    op.drop_index("ix_razorpay_orders_payment_id", table_name="razorpay_orders")
    op.drop_index("ix_razorpay_orders_customer_id", table_name="razorpay_orders")
    op.drop_index("ix_razorpay_orders_company_id", table_name="razorpay_orders")
    op.drop_table("razorpay_orders")

    op.drop_index("uq_payment_tx_verified_gateway_payment_id", table_name="payment_transactions")
    op.drop_column("payment_transactions", "gateway_payment_id")
    op.drop_column("payment_transactions", "gateway_order_id")

    op.drop_column("company_payment_settings", "razorpay_live_webhook_secret_enc")
    op.drop_column("company_payment_settings", "razorpay_live_key_secret_enc")
    op.drop_column("company_payment_settings", "razorpay_live_key_id")
    op.drop_column("company_payment_settings", "razorpay_test_webhook_secret_enc")
    op.drop_column("company_payment_settings", "razorpay_test_key_secret_enc")
    op.drop_column("company_payment_settings", "razorpay_test_key_id")
    op.drop_column("company_payment_settings", "razorpay_mode")
    op.drop_column("company_payment_settings", "razorpay_enabled")
