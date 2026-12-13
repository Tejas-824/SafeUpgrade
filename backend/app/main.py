# FastAPI app (step 1): health check, dependency-file upload/parse, and paginated knowledge-base browsing.
import math

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.cache.store import QuotaError
from app.config import get_settings
from app.db import get_db
from app.errors import DependencyParseError
from app.models import Chunk, Library, Release
from app.parsers import parse_dependency_file
from app.rag.llm import LLMError
from app.rag.report import build_report
from app.rag.targets import suggest_targets
from app.ratelimit import RateLimiter
from app.schemas import (
    Ecosystem,
    LibrarySummary,
    Page,
    ParseResult,
    ReleaseSummary,
    ReportRequest,
    ReportResponse,
    TargetSuggestions,
)

settings = get_settings()
report_limiter = RateLimiter(limit=settings.report_rate_limit, window_seconds=3600)
app = FastAPI(title="SafeUpgrade API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(DependencyParseError)
async def parse_error_handler(_: Request, exc: DependencyParseError) -> JSONResponse:
    # Same {"detail": ...} shape FastAPI uses elsewhere, plus a machine-readable code for the UI.
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, "code": exc.code})


def _like_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable.") from exc
    return {"status": "ok"}


@app.post("/api/parse", response_model=ParseResult)
async def parse_upload(file: UploadFile = File(...)) -> ParseResult:
    # Read at most limit+1 bytes so an oversized upload can never fill memory.
    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise DependencyParseError(
            "file_too_large", f"File is larger than {settings.max_upload_bytes // 1024} KB.", status_code=413
        )
    return parse_dependency_file(file.filename or "", raw)


@app.get("/api/libraries", response_model=Page[LibrarySummary])
def list_libraries(
    ecosystem: Ecosystem | None = None,
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[LibrarySummary]:
    filters = []
    if ecosystem:
        filters.append(Library.ecosystem == ecosystem)
    if q and q.strip():
        filters.append(Library.name.ilike(f"%{_like_escape(q.strip())}%", escape="\\"))

    total = db.scalar(select(func.count()).select_from(Library).where(*filters)) or 0
    release_count = select(func.count(Release.id)).where(Release.library_id == Library.id).correlate(Library).scalar_subquery()
    latest = (
        select(Release.version).where(Release.library_id == Library.id)
        .order_by(Release.major.desc(), Release.minor.desc(), Release.patch.desc())
        .limit(1).correlate(Library).scalar_subquery()
    )
    rows = db.execute(
        select(Library, release_count, latest).where(*filters)
        .order_by(Library.name).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        LibrarySummary(ecosystem=lib.ecosystem, name=lib.name, github_repo=lib.github_repo,
                       release_count=count, latest_version=newest)
        for lib, count, newest in rows
    ]
    return Page[LibrarySummary](items=items, total=total, page=page, page_size=page_size,
                                pages=max(1, math.ceil(total / page_size)))


@app.get("/api/releases", response_model=Page[ReleaseSummary])
def list_releases(
    ecosystem: Ecosystem,
    library: str = Query(..., min_length=1, max_length=100),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[ReleaseSummary]:
    lib = db.scalar(select(Library).where(Library.ecosystem == ecosystem, Library.name == library.strip().lower()))
    if lib is None:
        raise HTTPException(status_code=404, detail=f"'{library}' is not in the knowledge base yet.")

    total = db.scalar(select(func.count()).select_from(Release).where(Release.library_id == lib.id)) or 0
    chunk_count = select(func.count(Chunk.id)).where(Chunk.release_id == Release.id).correlate(Release).scalar_subquery()
    rows = db.execute(
        select(Release, chunk_count).where(Release.library_id == lib.id)
        .order_by(Release.major.desc(), Release.minor.desc(), Release.patch.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        ReleaseSummary(version=r.version, title=r.title, published_at=r.published_at,
                       source_url=r.source_url, chunk_count=count)
        for r, count in rows
    ]
    return Page[ReleaseSummary](items=items, total=total, page=page, page_size=page_size,
                                pages=max(1, math.ceil(total / page_size)))

@app.post("/api/report", response_model=ReportResponse, dependencies=[Depends(report_limiter.check)])
def create_report(req: ReportRequest, db: Session = Depends(get_db)) -> ReportResponse:
    # Maps each failure to a clear HTTP status so the UI can show a helpful message.
    try:
        return build_report(db, req)
    except ValueError as exc:       # bad or reversed versions
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:      # library not in the knowledge base
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except QuotaError as exc:       # today's free AI limit reached
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:         # provider quota, bad key, provider down
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@app.get("/api/targets", response_model=TargetSuggestions)
def get_targets(
    ecosystem: Ecosystem,
    library: str = Query(..., min_length=1, max_length=100),
    current: str = Query(..., pattern=r"^v?\d+\.\d+\.\d+$"),
    db: Session = Depends(get_db),
) -> TargetSuggestions:
    # Quick-pick upgrade targets for one library (latest in my major, next major, latest).
    try:
        return suggest_targets(db, ecosystem, library, current)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


    