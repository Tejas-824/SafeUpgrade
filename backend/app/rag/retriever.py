# Step 2 retrieval: finds release-note chunks strictly between the user's old and new version (vector search only).
# The version window is an exact SQL filter on integer columns; similarity only ranks chunks inside that window.
from dataclasses import dataclass

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.ingestion.embedder import embed_query
from app.models import Chunk, Library, Release
from app.parsers.versions import parse_stable

DEFAULT_QUERY = "breaking changes, removed or renamed APIs, deprecations, migration steps required when upgrading"
MAX_TOP_K = 50


@dataclass
class RetrievedChunk:
    chunk_id: int
    library: str
    version: str
    heading: str | None
    content: str
    source_url: str
    distance: float  # cosine distance: lower = more relevant


def retrieve(
    db: Session,
    ecosystem: str,
    library: str,
    from_version: str,
    to_version: str,
    query: str | None = None,
    top_k: int = 12,
) -> list[RetrievedChunk]:
    old, new = parse_stable(from_version), parse_stable(to_version)
    if old is None or new is None:
        raise ValueError("Versions must look like 1.2.3.")
    if old >= new:
        raise ValueError("The target version must be newer than the current version.")
    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be between 1 and {MAX_TOP_K}.")

    lib = db.scalar(select(Library).where(Library.ecosystem == ecosystem, Library.name == library.strip().lower()))
    if lib is None:
        raise LookupError(f"'{library}' is not in the knowledge base yet.")

    version = tuple_(Release.major, Release.minor, Release.patch)
    distance = Chunk.embedding.cosine_distance(embed_query(query or DEFAULT_QUERY))
    rows = db.execute(
        select(Chunk, Release, distance.label("distance"))
        .join(Release, Release.id == Chunk.release_id)
        .where(Chunk.library_id == lib.id, version > tuple_(*old), version <= tuple_(*new))
        .order_by(distance)
        .limit(top_k)
    ).all()

    return [
        RetrievedChunk(
            chunk_id=c.id, library=lib.name, version=r.version, heading=c.heading,
            content=c.content, source_url=r.source_url, distance=float(d),
        )
        for c, r, d in rows
    ]