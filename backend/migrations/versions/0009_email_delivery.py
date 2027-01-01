"""Durable transactional email delivery metadata; existing fixture emails stay local."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_outbox", sa.Column("delivery_state", sa.String(20), server_default="pending", nullable=False)
    )
    op.add_column(
        "email_outbox", sa.Column("delivery_attempts", sa.Integer(), server_default="0", nullable=False)
    )
    for name in ("next_attempt_at", "lease_until", "delivered_at"):
        op.add_column("email_outbox", sa.Column(name, sa.DateTime(), nullable=True))
    op.add_column("email_outbox", sa.Column("last_error", sa.String(32), nullable=True))
    op.create_index(
        "ix_email_outbox_delivery", "email_outbox", ["delivery_state", "next_attempt_at", "lease_until"]
    )


def downgrade() -> None:
    op.drop_index("ix_email_outbox_delivery", table_name="email_outbox")
    with op.batch_alter_table("email_outbox") as batch:
        for name in (
            "last_error",
            "delivered_at",
            "lease_until",
            "next_attempt_at",
            "delivery_attempts",
            "delivery_state",
        ):
            batch.drop_column(name)
