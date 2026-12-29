"""Operator-issued registrations and optional database-backed encrypted files."""

from alembic import op
import sqlalchemy as sa

revision = "0002_pilot"
down_revision = "0001_workspace"


def upgrade():
    op.create_table(
        "registration_codes",
        sa.Column("email", sa.String(254), primary_key=True),
        sa.Column("code_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("expires", sa.Integer, nullable=False),
    )
    op.create_table(
        "encrypted_files",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("payload", sa.LargeBinary, nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
    )


def downgrade():
    # Never silently discard saved data when reverting the schema.
    if op.get_bind().execute(sa.text("SELECT 1 FROM encrypted_files LIMIT 1")).first():
        raise RuntimeError("Migrate the encrypted project files before downgrading.")
    op.drop_table("encrypted_files")
    op.drop_table("registration_codes")
