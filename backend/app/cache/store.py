# Report cache + free-quota guard, both stored in Postgres.
# Cache key = prompt version + model + upgrade + a fingerprint of the stored release notes,
# so a new or edited release note automatically makes old cached reports stale.
import hashlib
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import LlmUsage, Release, ReportCache
from app.schemas import ReportResponse


class QuotaError(Exception):
    """Today's free AI quota is used up, or the AI is switched off."""


def kb_version(db: Session, library_id: int) -> str:
    """Fingerprint of everything we store for a library; changes whenever ingestion adds or edits a release."""
    hashes = db.scalars(select(Release.body_hash).where(Release.library_id == library_id).order_by(Release.id)).all()
    return hashlib.sha256("".join(hashes).encode()).hexdigest()[:16]


def make_key(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def get_cached(db: Session, key: str) -> ReportResponse | None:
    row = db.scalar(select(ReportCache).where(ReportCache.cache_key == key))
    if row is None:
        return None
    try:
        report = ReportResponse.model_validate(row.payload)
    except ValueError:
        return None  # saved in an older format: treat it as a miss and regenerate
    row.hits += 1
    db.commit()
    return report.model_copy(update={"cached": True})


def save_cached(db: Session, key: str, ecosystem: str, report: ReportResponse) -> None:
    stmt = (
        pg_insert(ReportCache)
        .values(
            cache_key=key, ecosystem=ecosystem, library=report.library,
            from_version=report.from_version, to_version=report.to_version,
            payload=report.model_dump(mode="json"),
        )
        .on_conflict_do_nothing(index_elements=["cache_key"])  # two requests at once: first one wins
    )
    db.execute(stmt)
    db.commit()


def reserve_llm_call(db: Session) -> None:
    """Counts one fresh AI call for today. Raises QuotaError when the daily limit is reached."""
    settings = get_settings()
    if not settings.llm_enabled:
        raise QuotaError("AI reports are switched off right now.")
    today = datetime.now(timezone.utc).date()
    stmt = (
        pg_insert(LlmUsage)
        .values(day=today, calls=1)
        .on_conflict_do_update(index_elements=[LlmUsage.day], set_={"calls": LlmUsage.calls + 1})
        .returning(LlmUsage.calls)
    )
    calls = db.execute(stmt).scalar_one()
    if calls > settings.llm_daily_limit:
        db.rollback()  # undo the count we just added
        raise QuotaError(
            f"Today's free AI limit ({settings.llm_daily_limit} new reports) is used up. "
            "Saved reports still work. Try again tomorrow."
        )
    db.commit()

def refund_llm_call(db: Session) -> None:
    """Gives back today's count when an AI call failed, so errors don't eat the free quota."""
    today = datetime.now(timezone.utc).date()
    db.execute(update(LlmUsage).where(LlmUsage.day == today, LlmUsage.calls > 0).values(calls=LlmUsage.calls - 1))
    db.commit()    