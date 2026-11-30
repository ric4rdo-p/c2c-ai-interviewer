"""Create the sessions table."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("session_id", sa.String(32), primary_key=True),
        sa.Column("student_id", sa.String(128), nullable=False),
        sa.Column("track", sa.String(16), nullable=False),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", sa.Text(), nullable=False),
    )
    op.create_index("idx_sessions_student", "sessions", ["student_id", "started_at"])


def downgrade() -> None:
    op.drop_index("idx_sessions_student", table_name="sessions")
    op.drop_table("sessions")
