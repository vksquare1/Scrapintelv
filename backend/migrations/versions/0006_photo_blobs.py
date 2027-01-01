"""Private photo data for shared managed database sandbox."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "photo_blobs",
        sa.Column("photo_id", sa.String(length=36), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint("length(content) BETWEEN 1 AND 5000000", name=op.f("ck_photo_blobs_content_size")),
        sa.ForeignKeyConstraint(
            ["photo_id"], ["photos.id"], name=op.f("fk_photo_blobs_photo_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("photo_id", name=op.f("pk_photo_blobs")),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE photo_blobs ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE photo_blobs FROM PUBLIC, anon, authenticated, service_role")


def downgrade() -> None:
    op.drop_table("photo_blobs")
