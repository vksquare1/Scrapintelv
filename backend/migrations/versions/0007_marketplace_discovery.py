"""Public discovery opt-in and buyer requirements."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "public_lots",
        sa.Column(
            "lot_id",
            sa.String(36),
            sa.ForeignKey("lots.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "buyer_requirements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("buyer_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("metal", sa.String(20), sa.ForeignKey("metals.code"), nullable=False),
        sa.Column("grade", sa.String(100), nullable=False),
        sa.Column("quantity_kg", sa.Integer(), nullable=False),
        sa.Column("contamination", sa.String(100), nullable=False),
        sa.Column("destination", sa.String(100), nullable=False),
        sa.Column("needed_by", sa.Date(), nullable=False),
        sa.Column("target_cents", sa.Integer()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("public", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "status IN ('open', 'paused', 'closed')",
            name=op.f("ck_buyer_requirements_status"),
        ),
        sa.CheckConstraint("quantity_kg > 0", name=op.f("ck_buyer_requirements_quantity")),
    )
    op.create_index("ix_requirements_buyer", "buyer_requirements", ["buyer_id"])
    op.create_index("ix_requirements_status_updated", "buyer_requirements", ["status", "updated_at"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("public_lots", "buyer_requirements"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated, service_role")
        # A database operator must separately approve runtime privileges for new tables.


def downgrade() -> None:
    op.drop_table("buyer_requirements")
    op.drop_table("public_lots")
