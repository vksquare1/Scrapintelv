"""catalogue and fees"""

from datetime import date, datetime

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

METALS = [
    ("Copper", "7404", "Copper", "Kupfer", "तांबा", ""),
    ("Aluminium", "7602", "Aluminium", "Aluminium", "एल्युमिनियम", "aluminum एल्यूमीनियम"),
    ("Zinc", "7902", "Zinc", "Zink", "जिंक", "जस्ता"),
]
FOLLOWS = ("lots", "market_prices")


def upgrade() -> None:
    metals = op.create_table(
        "metals",
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("hs", sa.String(length=10), nullable=False),
        sa.Column("name_en", sa.String(length=60), nullable=False),
        sa.Column("name_de", sa.String(length=60), nullable=False),
        sa.Column("name_hi", sa.String(length=60), nullable=False),
        sa.Column("synonyms", sa.String(length=200), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_metals")),
    )
    names = ("code", "hs", "name_en", "name_de", "name_hi", "synonyms")
    op.bulk_insert(
        metals,
        [
            dict(zip(names, row, strict=True)) | {"active": True, "position": n, "version": 1}
            for n, row in enumerate(METALS, 1)
        ],
    )
    settings = op.create_table(
        "platform_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("inspection_fee_cents", sa.Integer(), nullable=False),
        sa.Column("plan_cents", sa.Integer(), nullable=False),
        sa.Column("usd_rate", sa.Float(), nullable=False),
        sa.Column("inr_rate", sa.Float(), nullable=False),
        sa.Column("rates_date", sa.Date(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_platform_settings_single")),
        sa.CheckConstraint(
            "inspection_fee_cents > 0 AND plan_cents > 0 AND usd_rate > 0 AND inr_rate > 0",
            name=op.f("ck_platform_settings_amounts"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_settings")),
    )
    op.bulk_insert(
        settings,
        [
            {
                "id": 1, "inspection_fee_cents": 50_000, "plan_cents": 5_000,
                "usd_rate": 1.04, "inr_rate": 90.0,
                "rates_date": date(2026, 12, 31), "version": 1, "updated_at": datetime(2026, 12, 31),
            }
        ],
    )  # fmt: skip
    for table in FOLLOWS:  # Copies the table. env.py checks afterwards that nothing lost its link.
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(op.f(f"ck_{table}_metal"), type_="check")
            batch_op.create_foreign_key(op.f(f"fk_{table}_metal"), "metals", ["metal"], ["code"])


def downgrade() -> None:
    """Refused by the check below while a lot or price uses a metal that was added later."""
    for table in FOLLOWS:
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(op.f(f"fk_{table}_metal"), type_="foreignkey")
            batch_op.create_check_constraint(
                op.f(f"ck_{table}_metal"), "metal IN ('Copper', 'Aluminium', 'Zinc')"
            )
    op.drop_table("platform_settings")
    op.drop_table("metals")
