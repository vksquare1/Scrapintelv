"""Reported monthly trade observations, distinct from marketplace activity."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trade_observations",
        sa.Column("hs", sa.String(4), primary_key=True),
        sa.Column("period", sa.Date(), primary_key=True),
        sa.Column("net_weight_kg", sa.Integer(), nullable=False),
        sa.Column("estimated", sa.Boolean(), nullable=False),
        sa.Column("imported_at", sa.DateTime(), nullable=False),
        sa.Column("imported_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.CheckConstraint("net_weight_kg >= 0", name=op.f("ck_trade_observations_weight")),
        sa.CheckConstraint("hs IN ('7404', '7602', '7902')", name=op.f("ck_trade_observations_hs")),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE trade_observations ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE trade_observations FROM PUBLIC, anon, authenticated, service_role")


def downgrade() -> None:
    op.drop_table("trade_observations")
