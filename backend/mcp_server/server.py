# MCP server: exposes the SafeUpgrade pipeline as 4 tools that any MCP client (Claude Desktop, Cursor, scripts) can call.
# Runs over stdio, so nothing may print to stdout (that would corrupt the protocol): logs go to stderr.
# Each tool runs in a worker thread (@offload) so slow work never freezes the connection.
import asyncio
import faulthandler
import functools
import logging
import os
import sys
import time

from mcp.server.fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.cache.store import QuotaError
from app.config import get_settings
from app.db import SessionLocal
from app.errors import DependencyParseError
from app.models import Library, Release
from app.parsers import parse_dependency_file
from app.rag.llm import LLMError
from app.rag.report import build_report
from app.rag.retriever import retrieve
from app.schemas import ReportRequest

logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
if os.environ.get("SAFEUPGRADE_DEBUG"):  # debug only: if a tool hangs, print every thread's stack every 45 seconds
    faulthandler.dump_traceback_later(45, repeat=True, file=sys.stderr)
mcp = FastMCP("safeupgrade")

MAX_NOTES_CHARS = 6000
KNOWN_ERRORS = (ValueError, LookupError, DependencyParseError, QuotaError, LLMError, SQLAlchemyError)


def offload(fn):
    """Runs a blocking tool in a worker thread, so slow work never freezes the MCP connection, and logs timing."""

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        start = time.perf_counter()
        print(f"[mcp] {fn.__name__} started", file=sys.stderr, flush=True)
        try:
            return await asyncio.to_thread(fn, *args, **kwargs)
        finally:
            print(f"[mcp] {fn.__name__} finished in {time.perf_counter() - start:.1f}s", file=sys.stderr, flush=True)

    return wrapper


def _fail(exc: Exception) -> dict:
    """Turns any expected failure into a clean message the AI client can read, instead of a crash."""
    if isinstance(exc, SQLAlchemyError):
        return {"error": "The database is unavailable right now. Try again in a moment."}
    if isinstance(exc, DependencyParseError):
        return {"error": exc.message, "code": exc.code}
    return {"error": str(exc)}


@mcp.tool()
@offload
def parse_dependencies(filename: str, content: str) -> dict:
    """Parse the TEXT of a package.json or requirements.txt. Pass the file name (package.json or
    requirements.txt) and its full contents. Returns each dependency with its guessed current version."""
    if len(content.encode("utf-8")) > get_settings().max_upload_bytes:
        return {"error": "The file content is too large (limit 512 KB)."}
    try:
        return parse_dependency_file(filename, content.encode("utf-8")).model_dump(mode="json")
    except KNOWN_ERRORS as exc:
        return _fail(exc)


@mcp.tool()
@offload
def get_changelog(ecosystem: str, library: str, version: str) -> dict:
    """Get the stored release notes of ONE version. ecosystem is 'npm' or 'pypi', version looks like 19.0.0."""
    if ecosystem not in ("npm", "pypi"):
        return {"error": "ecosystem must be 'npm' or 'pypi'."}
    wanted = version.strip().lstrip("v")
    try:
        with SessionLocal() as db:
            release = db.scalar(
                select(Release)
                .join(Library, Library.id == Release.library_id)
                .where(Library.ecosystem == ecosystem, Library.name == library.strip().lower(), Release.version == wanted)
            )
            if release is None:
                return {"error": f"No stored release notes for {library} {wanted}."}
            return {
                "library": library.strip().lower(),
                "version": release.version,
                "title": release.title,
                "published_at": release.published_at.isoformat() if release.published_at else None,
                "source_url": release.source_url,
                "notes": release.body[:MAX_NOTES_CHARS],
                "truncated": len(release.body) > MAX_NOTES_CHARS,
            }
    except KNOWN_ERRORS as exc:
        return _fail(exc)


@mcp.tool()
@offload
def search_release_notes(
    ecosystem: str, library: str, from_version: str, to_version: str, query: str | None = None, top_k: int = 6
) -> dict:
    """Search the release notes between two versions (hybrid search: meaning + keywords). Optional query
    focuses the search, e.g. 'removed APIs'. Returns the best matching note sections with their source links."""
    if query and len(query) > 300:
        return {"error": "The query is too long (limit 300 characters)."}
    try:
        with SessionLocal() as db:
            chunks = retrieve(
                db, ecosystem, library, from_version, to_version,
                query=query, top_k=max(1, min(top_k, 20)), mode="hybrid",
            )
        return {
            "count": len(chunks),
            "results": [
                {
                    "version": c.version,
                    "heading": c.heading,
                    "source_url": c.source_url,
                    "content": c.content[:1500],
                    "score": round(c.score, 4),
                }
                for c in chunks
            ],
        }
    except KNOWN_ERRORS as exc:
        return _fail(exc)


@mcp.tool()
@offload
def compare_versions(ecosystem: str, library: str, from_version: str, to_version: str) -> dict:
    """The full SafeUpgrade report for one upgrade: a verdict (safe, caution, breaks, unsure), a headline,
    the top fixes with source numbers, and the sources. Uses the free AI quota unless the answer is already cached."""
    try:
        req = ReportRequest(ecosystem=ecosystem, library=library, from_version=from_version, to_version=to_version)
        with SessionLocal() as db:
            report = build_report(db, req)
    except KNOWN_ERRORS as exc:
        return _fail(exc)
    data = report.model_dump(mode="json")
    for citation in data["citations"]:
        citation.pop("content", None)  # keep the answer small; use get_changelog or search for full text
    return data


if __name__ == "__main__":
    # Load the embedding model now, in the main thread. Importing it for the first time inside a worker thread hung here.
    from app.ingestion.embedder import _model

    _model()
    mcp.run()  # stdio transport