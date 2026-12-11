"""add report cache and llm usage tables

Revision ID: 0002
Revises: 0001
"""
# Second migration: a table for cached reports and a per-day counter for AI calls.
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "report_cache",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("cache_key", sa.String(64), nullable=False),
        sa.Column("ecosystem", sa.String(10), nullable=False),
        sa.Column("library", sa.String(100), nullable=False),
        sa.Column("from_version", sa.String(50), nullable=False),
        sa.Column("to_version", sa.String(50), nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        sa.Column("hits", sa.Integer, server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("cache_key", name="uq_report_cache_key"),
        sa.CheckConstraint("hits >= 0", name="ck_report_cache_hits"),
    )
    op.create_table(
        "llm_usage",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("calls", sa.Integer, server_default="0", nullable=False),
        sa.CheckConstraint("calls >= 0", name="ck_llm_usage_calls"),
    )


def downgrade() -> None:
    op.drop_table("llm_usage")
    op.drop_table("report_cache")