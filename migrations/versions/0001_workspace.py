"""Workspace schema, baseline 4.0."""

from alembic import op
import sqlalchemy as sa

revision = "0001_workspace"
down_revision = None


def upgrade():
    c = sa.Column
    uid = sa.String(32)
    op.create_table(
        "users",
        c("id", uid, primary_key=True),
        c("email", sa.String(254), unique=True, nullable=False),
        c("password", sa.Text, nullable=False),
        c("revision", sa.Integer, nullable=False),
        c("reset_hash", sa.String(64), unique=True),
        c("expires", sa.Integer),
    )
    op.create_table(
        "projects",
        c("id", uid, primary_key=True),
        c("owner", uid, index=True, nullable=False),
        c("name", sa.String(100), nullable=False),
        c("created", sa.String(40)),
        c("retention_days", sa.Integer),
    )
    op.create_table(
        "members",
        c("project", uid, primary_key=True),
        c("user", uid, primary_key=True),
        c("role", sa.String(16), nullable=False),
    )
    op.create_table(
        "invitations",
        c("code_hash", sa.String(64), primary_key=True),
        c("email", sa.String(254), nullable=False),
        c("role", sa.String(16), nullable=False),
        c("project", uid, index=True, nullable=False),
        c("expires", sa.Integer),
    )
    op.create_table(
        "resources",
        c("id", uid, primary_key=True),
        c("project", uid, index=True, nullable=False),
        c("kind", uid, nullable=False),
        c("name", sa.String(160), nullable=False),
        c("user", uid, nullable=False),
        c("created", sa.String(40)),
        c("details", sa.JSON, nullable=False),
        c("parent", uid),
    )
    op.create_table(
        "audit",
        c("id", uid, primary_key=True),
        c("project", uid, index=True),
        c("user", uid),
        c("created", sa.String(40)),
        c("action", sa.String(100)),
    )


def downgrade():
    for table in ("audit", "resources", "invitations", "members", "projects", "users"):
        op.drop_table(table)
