# Retrieval inside the user's version window: vector, hybrid (vector + keyword, merged with RRF), or hybrid + rerank.
# Chunks under Documentation / Chores / CI / Internal headings are dropped by default: they are not breaking changes.
import re
from dataclasses import dataclass

from sqlalchemy import func, literal_column, or_, select, true, tuple_
from sqlalchemy.orm import Session

from app.ingestion.embedder import embed_query
from app.models import Chunk, Library, Release
from app.parsers.versions import parse_stable
from app.rag.reranker import rerank

DEFAULT_QUERY = "breaking changes, removed or renamed APIs, deprecations, migration steps required when upgrading"
KEYWORD_QUERY = "breaking or removed or removes or deprecated or renamed or dropped or migration or migrate or incompatible"
MAX_TOP_K = 50
CANDIDATES = 40   # how many chunks each search contributes before merging
RRF_K = 60        # standard Reciprocal Rank Fusion constant
RERANK_POOL = 30  # hybrid candidates passed to the reranker
MODES = ("vector", "hybrid", "rerank")

# Same idea twice: one regex for Postgres (\y = word boundary) and one for Python.
NOISE_SQL = r"^[^a-z]*(documentation|docs?|chores?|internal|ci|tests?|build|miscellaneous|misc)\y"
NOISE_PY = re.compile(r"^\W*(documentation|docs?|chores?|internal|ci|tests?|build|miscellaneous|misc)\b", re.I)
_ANCHOR_WORDS = ("break", "migrat", "remov", "deprecat", "upgrad")


@dataclass
class RetrievedChunk:
    chunk_id: int
    library: str
    version: str
    heading: str | None
    content: str
    source_url: str
    distance: float | None = None  # cosine distance (None if only keyword search found it)
    score: float = 0.0             # final ranking score (higher = more relevant)


def _window(old: tuple[int, int, int], new: tuple[int, int, int]):
    # Exact SQL filter on integer columns: old < release <= new.
    version = tuple_(Release.major, Release.minor, Release.patch)
    return version > tuple_(*old), version <= tuple_(*new)


def _signal_only(exclude_noise: bool):
    # Keeps chunks with no heading, drops chunks whose heading says docs/chore/CI/internal.
    if not exclude_noise:
        return true()
    return or_(Chunk.heading.is_(None), Chunk.heading.op("!~*")(NOISE_SQL))


def _vector_rows(db: Session, lib_id: int, old, new, query: str, limit: int, exclude_noise: bool):
    distance = Chunk.embedding.cosine_distance(embed_query(query))
    return db.execute(
        select(Chunk, Release, distance.label("distance"))
        .join(Release, Release.id == Chunk.release_id)
        .where(Chunk.library_id == lib_id, *_window(old, new), _signal_only(exclude_noise))
        .order_by(distance).limit(limit)
    ).all()


def _keyword_rows(db: Session, lib_id: int, old, new, limit: int, exclude_noise: bool):
    tsquery = func.websearch_to_tsquery(literal_column("'english'"), KEYWORD_QUERY)
    rank = func.ts_rank_cd(Chunk.tsv, tsquery)
    return db.execute(
        select(Chunk, Release, rank.label("rank"))
        .join(Release, Release.id == Chunk.release_id)
        .where(Chunk.library_id == lib_id, *_window(old, new), _signal_only(exclude_noise), Chunk.tsv.op("@@")(tsquery))
        .order_by(rank.desc()).limit(limit)
    ).all()


def _to_chunk(name: str, chunk: Chunk, release: Release, distance: float | None, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk.id, library=name, version=release.version, heading=chunk.heading,
        content=chunk.content, source_url=release.source_url, distance=distance, score=score,
    )


def retrieve(
    db: Session,
    ecosystem: str,
    library: str,
    from_version: str,
    to_version: str,
    query: str | None = None,
    top_k: int = 12,
    mode: str = "vector",
    exclude_noise: bool = True,
) -> list[RetrievedChunk]:
    old, new = parse_stable(from_version), parse_stable(to_version)
    if old is None or new is None:
        raise ValueError("Versions must look like 1.2.3.")
    if old >= new:
        raise ValueError("The target version must be newer than the current version.")
    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be between 1 and {MAX_TOP_K}.")
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}.")

    lib = db.scalar(select(Library).where(Library.ecosystem == ecosystem, Library.name == library.strip().lower()))
    if lib is None:
        raise LookupError(f"'{library}' is not in the knowledge base yet.")

    limit = top_k if mode == "vector" else CANDIDATES
    vector_rows = _vector_rows(db, lib.id, old, new, query or DEFAULT_QUERY, limit, exclude_noise)

    if mode == "vector":
        return [_to_chunk(lib.name, c, r, float(d), 1.0 - float(d)) for c, r, d in vector_rows]

    # hybrid: merge the two ranked lists with RRF
    keyword_rows = _keyword_rows(db, lib.id, old, new, CANDIDATES, exclude_noise)
    scores: dict[int, float] = {}
    found: dict[int, tuple[Chunk, Release, float | None]] = {}
    for rows, has_distance in ((vector_rows, True), (keyword_rows, False)):
        for rank, (chunk, release, value) in enumerate(rows, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (RRF_K + rank)
            previous = found.get(chunk.id)
            distance = float(value) if has_distance else (previous[2] if previous else None)
            found[chunk.id] = (chunk, release, distance)

    pool = RERANK_POOL if mode == "rerank" else top_k
    best = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:pool]
    results = [_to_chunk(lib.name, *found[cid], scores[cid]) for cid in best]
    if mode == "rerank":
        results = rerank(query or DEFAULT_QUERY, results)[:top_k]
    return results


def get_window(db: Session, ecosystem: str, library: str, from_version: str, to_version: str):
    """Validates the range, finds the library, and returns every stored release inside it (oldest first)."""
    old, new = parse_stable(from_version), parse_stable(to_version)
    if old is None or new is None:
        raise ValueError("Versions must look like 1.2.3.")
    if old >= new:
        raise ValueError("The target version must be newer than the current version.")
    lib = db.scalar(select(Library).where(Library.ecosystem == ecosystem, Library.name == library.strip().lower()))
    if lib is None:
        raise LookupError(f"'{library}' is not in the knowledge base yet.")
    releases = db.scalars(
        select(Release).where(Release.library_id == lib.id, *_window(old, new))
        .order_by(Release.major, Release.minor, Release.patch)
    ).all()
    return lib, old, new, list(releases)


def anchor_chunks(db: Session, lib: Library, releases: list[Release], old: tuple[int, int, int], limit: int = 3):
    """The first release of each new major version in the window: that is where the biggest changes are announced."""
    firsts: dict[int, Release] = {}
    for release in releases:  # oldest first
        if release.major > old[0] and release.major not in firsts:
            firsts[release.major] = release
    newest_first = list(firsts.values())[-2:][::-1]  # at most the two newest majors
    out: list[RetrievedChunk] = []
    for release in newest_first:
        all_rows = db.scalars(select(Chunk).where(Chunk.release_id == release.id).order_by(Chunk.chunk_index)).all()
        rows = [c for c in all_rows if not NOISE_PY.match(c.heading or "")]
        flagged = [c for c in rows if c.heading and any(w in c.heading.lower() for w in _ANCHOR_WORDS)]
        for chunk in (flagged or rows or all_rows)[:2]:
            out.append(_to_chunk(lib.name, chunk, release, None, 1.0))
    return out[:limit]