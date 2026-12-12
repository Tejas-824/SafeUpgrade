# Cleans the eval set: removes facts that only appear under Documentation/Chores/CI/Internal headings,
# because those are not breaking changes. Scenarios left with fewer than 2 facts are dropped. Dry run by default.
# Usage: python -m evals.prune [--write]
import argparse
import json

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Chunk, Library, Release
from app.rag.retriever import NOISE_PY
from evals.run_eval import SCENARIOS_FILE

MIN_FACTS = 2


def has_signal(db, scenario: dict, fact: dict) -> bool:
    """True if some chunk of that release contains the keywords under a non-noise heading."""
    rows = db.execute(
        select(Chunk.heading, Chunk.content)
        .join(Release, Release.id == Chunk.release_id)
        .join(Library, Library.id == Release.library_id)
        .where(
            Library.ecosystem == scenario["ecosystem"],
            Library.name == scenario["library"],
            Release.version == fact["version"],
        )
    ).all()
    return any(
        all(k.lower() in content.lower() for k in fact["keywords"]) and not NOISE_PY.match(heading or "")
        for heading, content in rows
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove noisy facts from the eval scenarios.")
    parser.add_argument("--write", action="store_true", help="save the cleaned scenarios.json")
    args = parser.parse_args()

    scenarios = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
    kept: list[dict] = []
    facts_before = sum(len(s["facts"]) for s in scenarios)

    with SessionLocal() as db:
        for s in scenarios:
            good = []
            for fact in s["facts"]:
                if has_signal(db, s, fact):
                    good.append(fact)
                else:
                    print(f"[REMOVED] {s['id']}: {fact['keywords']} (only in docs/chore sections)")
            if len(good) >= MIN_FACTS:
                kept.append({**s, "facts": good})
            else:
                print(f"[DROPPED] {s['id']}: fewer than {MIN_FACTS} real facts left")

    facts_after = sum(len(s["facts"]) for s in kept)
    print(f"\nScenarios: {len(scenarios)} -> {len(kept)}   Facts: {facts_before} -> {facts_after}")
    if args.write:
        SCENARIOS_FILE.write_text(json.dumps(kept, indent=2), encoding="utf-8")
        print("Saved to evals/scenarios.json.")
    else:
        print("Dry run only. Add --write to save.")


if __name__ == "__main__":
    main()