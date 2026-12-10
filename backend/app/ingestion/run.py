# Ingestion CLI: GitHub releases -> split -> embed -> Postgres. Safe to re-run: unchanged releases are skipped.
# Commits after every release, so a crash or rate limit never loses finished work.
import argparse
import hashlib
import logging
import sys
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.ingestion.embedder import embed_documents
from app.ingestion.fetchers import GitHubError, iter_releases, to_release_record
from app.ingestion.sources import SOURCES, Source
from app.ingestion.splitter import split_release
from app.models import Chunk, Library, Release

log = logging.getLogger("ingest")


@dataclass
class Stats:
    new: int = 0
    updated: int = 0
    skipped: int = 0
    chunks: int = 0


def ingest_source(session: Session, source: Source, max_pages: int, token: str | None) -> Stats:
    stats = Stats()
    library = session.scalar(
        select(Library).where(Library.ecosystem == source.ecosystem, Library.name == source.name)
    )
    if library is None:
        library = Library(ecosystem=source.ecosystem, name=source.name, github_repo=source.repo)
        session.add(library)
        session.flush()
    elif library.github_repo != source.repo:
        library.github_repo = source.repo

    existing = {r.version: r for r in session.scalars(select(Release).where(Release.library_id == library.id))}
    seen: set[str] = set()

    for gh in iter_releases(source.repo, token, max_pages):
        rec = to_release_record(source, gh)
        if rec is None or rec.version in seen:
            continue
        seen.add(rec.version)

        body_hash = hashlib.sha256(rec.body.encode("utf-8")).hexdigest()
        row = existing.get(rec.version)
        if row is not None and row.body_hash == body_hash:
            stats.skipped += 1
            continue

        pieces = split_release(source.name, rec.version, rec.body)
        if not pieces:
            continue
        vectors = embed_documents([p.content for p in pieces])

        if row is None:
            row = Release(library_id=library.id, version=rec.version)
            session.add(row)
            stats.new += 1
        else:
            session.execute(delete(Chunk).where(Chunk.release_id == row.id))
            stats.updated += 1
        row.major, row.minor, row.patch = rec.major, rec.minor, rec.patch
        row.tag, row.title, row.body, row.body_hash = rec.tag, rec.title, rec.body, body_hash
        row.source_url, row.published_at = rec.source_url, rec.published_at
        session.flush()

        session.add_all(
            Chunk(
                release_id=row.id, library_id=library.id, chunk_index=p.index,
                heading=p.heading, content=p.content, embedding=vec,
            )
            for p, vec in zip(pieces, vectors)
        )
        session.commit()
        stats.chunks += len(pieces)

    session.commit()
    return stats


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Ingest release notes into the knowledge base.")
    parser.add_argument("--only", nargs="*", default=[], help="library names, e.g. --only react pydantic")
    parser.add_argument("--max-pages", type=int, default=5, help="GitHub pages (100 releases each), 1-20")
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 20:
        parser.error("--max-pages must be between 1 and 20")

    known = {s.name for s in SOURCES}
    unknown = set(args.only) - known
    if unknown:
        parser.error(f"unknown library: {', '.join(sorted(unknown))}. Known: {', '.join(sorted(known))}")
    sources = [s for s in SOURCES if not args.only or s.name in args.only]

    token = get_settings().github_token
    failures = 0
    for source in sources:
        log.info("Ingesting %s/%s from %s", source.ecosystem, source.name, source.repo)
        try:
            with SessionLocal() as session:
                s = ingest_source(session, source, args.max_pages, token)
            log.info("  new=%d updated=%d skipped=%d chunks=%d", s.new, s.updated, s.skipped, s.chunks)
        except GitHubError as exc:
            failures += 1
            log.error("  FAILED: %s", exc)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())