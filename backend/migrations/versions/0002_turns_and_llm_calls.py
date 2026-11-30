"""Split each session's JSON blob into turns and llm_calls tables.

Existing sessions are copied over, then the blob column is dropped.
"""

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

sessions = sa.table(
    "sessions",
    sa.column("session_id", sa.String),
    sa.column("data", sa.Text),
    sa.column("turn_count", sa.Integer),
    sa.column("feedback", sa.JSON),
)


def utc(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value).astimezone(UTC) if value else None


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("turn_count", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("feedback", sa.JSON(), nullable=True))

    turns = op.create_table(
        "turns",
        sa.Column(
            "session_id", sa.String(32), sa.ForeignKey("sessions.session_id"), primary_key=True
        ),
        sa.Column("turn_index", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("question_id", sa.String(32), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_turns_question", "turns", ["question_id"])
    llm_calls = op.create_table(
        "llm_calls",
        sa.Column(
            "session_id", sa.String(32), sa.ForeignKey("sessions.session_id"), primary_key=True
        ),
        sa.Column("call_index", sa.Integer(), primary_key=True),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    bind = op.get_bind()
    for session_id, data in bind.execute(sa.select(sessions.c.session_id, sessions.c.data)):
        blob = json.loads(data)
        bind.execute(
            sessions.update()
            .where(sessions.c.session_id == session_id)
            .values(turn_count=blob.get("turn_count", 0), feedback=blob.get("feedback"))
        )
        turn_rows = [
            {
                "session_id": session_id,
                "turn_index": i,
                "kind": t["kind"],
                "question_id": t.get("question_id"),
                "question_text": t["text"],
                "answer_text": t.get("answer"),
                "asked_at": utc(t["asked_at"]),
                "answered_at": utc(t.get("answered_at")),
            }
            for i, t in enumerate(blob.get("turns", []))
        ]
        call_rows = [
            {
                "session_id": session_id,
                "call_index": i,
                "purpose": c["purpose"],
                "model": c["model"],
                "input_tokens": c["input_tokens"],
                "output_tokens": c["output_tokens"],
                "cost_usd": c["cost_usd"],
                "created_at": utc(c["at"]),
            }
            for i, c in enumerate(blob.get("llm_calls", []))
        ]
        if turn_rows:
            op.bulk_insert(turns, turn_rows)
        if call_rows:
            op.bulk_insert(llm_calls, call_rows)

    with op.batch_alter_table("sessions") as batch:
        batch.alter_column("turn_count", existing_type=sa.Integer(), nullable=False)
        batch.drop_column("data")


def downgrade() -> None:
    """Drops the new tables without copying them back into a blob: rows created after the
    upgrade would not fit the old shape exactly, so downgrade is for empty dev databases."""
    op.drop_table("llm_calls")
    op.drop_index("idx_turns_question", table_name="turns")
    op.drop_table("turns")
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("data", sa.Text(), nullable=False, server_default="{}"))
        batch.drop_column("feedback")
        batch.drop_column("turn_count")
