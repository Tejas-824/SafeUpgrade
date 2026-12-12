# Eval runner: scores retrieval against scenarios with known answers (no LLM, so it costs no quota).
# 1) every expected fact is verified against the real release notes in the DB (ground truth check)
# 2) the retriever must surface a chunk from the right version containing the fact's keywords (recall@k)
# Usage: python -m evals.run_eval [--k 8] [--validate-only] [--min-recall 0.8]
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from app.observability import flush, log_event

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Library, Release
from app.rag.retriever import retrieve

SCENARIOS_FILE = Path(__file__).parent / "scenarios.json"
RESULTS_DIR = Path(__file__).parent / "results"


class Fact(BaseModel):
    version: str
    keywords: list[str] = Field(min_length=1)


class Scenario(BaseModel):
    id: str
    ecosystem: str
    library: str
    from_version: str
    to_version: str
    facts: list[Fact] = Field(min_length=1)


def load_scenarios() -> list[Scenario]:
    try:
        raw = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
        scenarios = [Scenario(**item) for item in raw]
    except (OSError, json.JSONDecodeError, ValidationError, TypeError) as exc:
        sys.exit(f"Cannot read scenarios.json: {exc}")
    ids = [s.id for s in scenarios]
    if len(ids) != len(set(ids)):
        sys.exit("scenarios.json has duplicate ids.")
    return scenarios


def fact_is_real(db: Session, s: Scenario, fact: Fact) -> bool:
    """Ground truth: the keywords really appear in that release's stored notes."""
    body = db.scalar(
        select(Release.body)
        .join(Library, Library.id == Release.library_id)
        .where(Library.ecosystem == s.ecosystem, Library.name == s.library, Release.version == fact.version)
    )
    return body is not None and all(k.lower() in body.lower() for k in fact.keywords)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate retrieval against known upgrade scenarios.")
    parser.add_argument("--k", type=int, default=8, help="chunks retrieved per scenario (1-50)")
    parser.add_argument("--mode", choices=["vector", "hybrid", "rerank"], default="vector", help="retrieval mode to score")
    parser.add_argument("--keep-noise", action="store_true", help="include docs/chore/CI sections (old behaviour)")
    parser.add_argument("--validate-only", action="store_true", help="only check facts against the DB")
    parser.add_argument("--min-recall", type=float, default=0.0, help="exit with code 1 if recall is below this")
    args = parser.parse_args()
    if not 1 <= args.k <= 50:
        parser.error("--k must be between 1 and 50")

    scenarios = load_scenarios()
    bad_facts = 0
    found = total = 0
    misses: list[str] = []
    rows = []
    started = time.perf_counter()

    with SessionLocal() as db:
        for s in scenarios:
            missing = [f for f in s.facts if not fact_is_real(db, s, f)]
            if missing:
                bad_facts += len(missing)
                for f in missing:
                    print(f"[BAD FACT] {s.id}: {f.version} {f.keywords} not found in stored release notes")
            if args.validate_only:
                continue

            try:
                chunks = retrieve(db, s.ecosystem, s.library, s.from_version, s.to_version, top_k=args.k, mode=args.mode, exclude_noise=not args.keep_noise)
            except (ValueError, LookupError) as exc:
                print(f"[ERROR] {s.id}: {exc}")
                total += len(s.facts)
                rows.append({"id": s.id, "hits": 0, "facts": len(s.facts), "error": str(exc)})
                continue

            hits = 0
            for f in s.facts:
                if any(c.version == f.version and all(k.lower() in c.content.lower() for k in f.keywords) for c in chunks):
                    hits += 1
                else:
                    print(f"[MISS] {s.id}: {f.version} {f.keywords}")
                    misses.append(f"{s.id}: {f.version} {f.keywords}")
            found += hits
            total += len(s.facts)
            rows.append({"id": s.id, "hits": hits, "facts": len(s.facts)})
            print(f"{s.id:<40} {hits}/{len(s.facts)}")

    if bad_facts:
        print(f"\n{bad_facts} expected fact(s) are not in the DB. Fix scenarios.json before trusting the scores.")
    if args.validate_only:
        print("Validation finished." if not bad_facts else "")
        return 1 if bad_facts else 0

    recall = found / total if total else 0.0
    print(f"\nRetrieval recall@{args.k} ({args.mode}): {found}/{total} = {recall:.1%}  ({time.perf_counter() - started:.1f}s)")
    log_event(
        "eval-run",
        {"mode": args.mode, "k": args.k, "noise_filter": not args.keep_noise},
        {
            "recall": round(recall, 4),
            "found": found,
            "total": total,
            "scenarios": len(scenarios),
            "misses": misses[:50],
        },
        {"seconds": round(time.perf_counter() - started, 1)},
    )
    flush()  # short script: send the trace before the program exits   
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / f"{args.mode}-k{args.k}.json").write_text(
        json.dumps(
            {"ran_at": datetime.now(timezone.utc).isoformat(), "k": args.k, "recall": recall, "scenarios": rows},
            indent=2,
        ),
        encoding="utf-8",
    )
    return 1 if bad_facts or recall < args.min_recall else 0


if __name__ == "__main__":
    sys.exit(main())