from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import EMBEDDING_DIM


class Base(DeclarativeBase):
    pass


class Library(Base):
    __tablename__ = "libraries"
    __table_args__ = (
        UniqueConstraint("ecosystem", "name", name="uq_libraries_ecosystem_name"),
        CheckConstraint("ecosystem IN ('npm', 'pypi')", name="ck_libraries_ecosystem"),
        CheckConstraint("length(name) > 0", name="ck_libraries_name_not_empty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ecosystem: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(100))
    github_repo: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (
        UniqueConstraint("library_id", "version", name="uq_releases_library_version"),
        CheckConstraint("major >= 0 AND minor >= 0 AND patch >= 0", name="ck_releases_version_parts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    library_id: Mapped[int] = mapped_column(ForeignKey("libraries.id", ondelete="CASCADE"))
    version: Mapped[str] = mapped_column(String(50))
    # major/minor/patch as integers so "which releases are between 4.17.0 and 5.1.0" is a SQL query.
    major: Mapped[int] = mapped_column(Integer)
    minor: Mapped[int] = mapped_column(Integer)
    patch: Mapped[int] = mapped_column(Integer)
    tag: Mapped[str] = mapped_column(String(100))
    title: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    body_hash: Mapped[str] = mapped_column(String(64))  # lets re-ingestion skip unchanged releases
    source_url: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("release_id", "chunk_index", name="uq_chunks_release_index"),
        CheckConstraint("chunk_index >= 0", name="ck_chunks_index"),
        CheckConstraint("length(content) > 0", name="ck_chunks_content_not_empty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"))
    library_id: Mapped[int] = mapped_column(ForeignKey("libraries.id", ondelete="CASCADE"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(EMBEDDING_DIM), nullable=False)  # semantic search
    # Postgres keeps this full-text column in sync automatically (keyword search).
    tsv = mapped_column(TSVECTOR, Computed("to_tsvector('english', content)", persisted=True))

class ReportCache(Base):
    """A finished report, stored so the same upgrade question never calls the AI twice."""
    __tablename__ = "report_cache"
    __table_args__ = (
        UniqueConstraint("cache_key", name="uq_report_cache_key"),
        CheckConstraint("hits >= 0", name="ck_report_cache_hits"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(64))
    ecosystem: Mapped[str] = mapped_column(String(10))
    library: Mapped[str] = mapped_column(String(100))
    from_version: Mapped[str] = mapped_column(String(50))
    to_version: Mapped[str] = mapped_column(String(50))
    payload = mapped_column(JSONB, nullable=False)
    hits: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LlmUsage(Base):
    """How many fresh AI reports were generated on each day (protects the free quota)."""
    __tablename__ = "llm_usage"
    __table_args__ = (CheckConstraint("calls >= 0", name="ck_llm_usage_calls"),)

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, server_default="0")    