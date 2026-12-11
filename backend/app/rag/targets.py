# Suggests upgrade targets for one library from the stored releases, so the UI can default to a small,
# accurate crash test ("latest in my major") instead of the biggest possible jump.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Library, Release
from app.parsers.versions import parse_stable
from app.schemas import TargetSuggestions


def suggest_targets(db: Session, ecosystem: str, library: str, current: str) -> TargetSuggestions:
    cur = parse_stable(current)
    if cur is None:
        raise ValueError("Versions must look like 1.2.3.")
    lib = db.scalar(select(Library).where(Library.ecosystem == ecosystem, Library.name == library.strip().lower()))
    if lib is None:
        raise LookupError(f"'{library}' is not in the knowledge base yet.")

    rows = db.execute(
        select(Release.major, Release.minor, Release.patch, Release.version).where(Release.library_id == lib.id)
    ).all()
    newer = sorted((r.major, r.minor, r.patch, r.version) for r in rows if (r.major, r.minor, r.patch) > cur)

    in_major = [r for r in newer if r[0] == cur[0]]
    higher_majors = sorted({r[0] for r in newer if r[0] > cur[0]})
    next_major = [r for r in newer if r[0] == higher_majors[0]][-1][3] if higher_majors else None
    return TargetSuggestions(
        latest=newer[-1][3] if newer else None,
        latest_in_major=in_major[-1][3] if in_major else None,
        next_major=next_major,
    )