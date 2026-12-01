"""Add a version number to sessions, and allow one unfinished session per student.

The version stops two overlapping requests from overwriting each other. The partial unique
index stops two overlapping starts from creating two open sessions for the same student.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

OPEN = sa.text("state = 'in_progress'")


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="0"))
    with op.batch_alter_table("sessions") as batch:
        batch.alter_column("version", existing_type=sa.Integer(), server_default=None)
    op.create_index(
        "uq_sessions_one_open_per_student",
        "sessions",
        ["student_id"],
        unique=True,
        sqlite_where=OPEN,
        postgresql_where=OPEN,
    )


def downgrade() -> None:
    op.drop_index("uq_sessions_one_open_per_student", table_name="sessions")
    with op.batch_alter_table("sessions") as batch:
        batch.drop_column("version")
