"""Drop the access code hash from login tokens: login is now user ID + password only."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("login_tokens") as batch:
        batch.drop_column("code_hash")


def downgrade() -> None:
    with op.batch_alter_table("login_tokens") as batch:
        batch.add_column(sa.Column("code_hash", sa.String(64), nullable=False, server_default=""))
