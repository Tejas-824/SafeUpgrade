# Drafts eval scenarios from the stored release notes: picks release boundaries, pulls code-like names from
# lines that mention removals/deprecations, and writes them as expected facts. Dry-run by default; --write saves.
# Usage: python -m evals.mine [--per-library 5] [--max-facts 4] [--min-facts 2] [--minor] [--write]
import argparse
import json
import re

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Chunk, Library, Release
from evals.run_eval import SCENARIOS_FILE
from app.rag.retriever import NOISE_PY

SIGNAL = re.compile(r"remov|breaking|deprecat|renam|drop|no longer|replac|require", re.I)
CODE = re.compile(r"`([A-Za-z_][\w.\-/@]{3,40})`")
URL = re.compile(r"\(?https?://\S+")  # links are stripped first so commit hashes and domains never become facts
# identifiers written without backticks: dotted/snake_case (lodash.merge, validate_default) or camelCase (forwardRef)
IDENT = re.compile(r"\b[A-Za-z_]\w*(?:[._]\w+)+\b|\b[a-z]+[A-Z]\w*\b")
HASH = re.compile(r"^[0-9a-f]{7,40}$")
VERSION = re.compile(r"^v?\d+(\.\d+)*$")
STOP = {"true", "false", "null", "none", "undefined", "string", "number", "object", "this", "that",
        "e.g", "i.e", "etc", "next.js", "node.js", "react.js"}
WIDE_GAP = 10  # the "wide" scenario starts this many releases before the boundary


def is_good(name: str) -> bool:
    # Keep names that look like real API identifiers: camelCase, dotted, snake_case, dashed, or long.
    if HASH.match(name.lower()) or VERSION.match(name):
        return False  # a git commit hash or a version number, not an API name
    return any(c.isupper() for c in name[1:]) or any(c in name for c in "._-/@") or len(name) >= 9


def facts_for(db, release: Release, max_facts: int) -> list[dict]:
    rows = db.execute(
        select(Chunk.heading, Chunk.content).where(Chunk.release_id == release.id).order_by(Chunk.chunk_index)
    ).all()
    texts = [content for heading, content in rows if not NOISE_PY.match(heading or "")]
    seen: set[str] = set()
    facts: list[dict] = []
    for text in texts:
        for line in text.splitlines():
            if not SIGNAL.search(line):
                continue
            clean = URL.sub("", line)
            for name in CODE.findall(clean) + IDENT.findall(clean):
                key = name.lower()
                if key in STOP or key in seen or not is_good(name):
                    continue
                seen.add(key)
                facts.append({"version": release.version, "keywords": [name]})
                if len(facts) >= max_facts:
                    return facts
    return facts


def mine(per_library: int, max_facts: int, min_facts: int, minor: bool) -> list[dict]:
    scenarios: list[dict] = []
    with SessionLocal() as db:
        for lib in db.scalars(select(Library).order_by(Library.name)).all():
            releases = db.scalars(
                select(Release).where(Release.library_id == lib.id).order_by(Release.major, Release.minor, Release.patch)
            ).all()
            # boundaries: X.0.0 releases (or every X.Y.0 with --minor, and for 0.x libraries), newest first
            boundaries = [
                i for i, r in enumerate(releases)
                if i > 0 and r.patch == 0 and (minor or r.minor == 0 or r.major == 0)
            ]
            for i in list(reversed(boundaries))[:per_library]:
                target = releases[i]
                facts = facts_for(db, target, max_facts)
                if len(facts) < min_facts:
                    continue
                starts = [i - 1] + ([i - WIDE_GAP] if i - WIDE_GAP >= 0 and i - WIDE_GAP != i - 1 else [])
                for start in starts:
                    scenarios.append({
                        "id": f"{lib.name}-{releases[start].version}-to-{target.version}",
                        "ecosystem": lib.ecosystem,
                        "library": lib.name,
                        "from_version": releases[start].version,
                        "to_version": target.version,
                        "facts": facts,
                    })
    return scenarios


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft eval scenarios from stored release notes.")
    parser.add_argument("--per-library", type=int, default=5, help="newest boundaries per library (1-20)")
    parser.add_argument("--max-facts", type=int, default=4, help="facts per scenario (1-10)")
    parser.add_argument("--min-facts", type=int, default=2, help="skip scenarios with fewer facts (1-10)")
    parser.add_argument("--minor", action="store_true", help="also use X.Y.0 releases as upgrade targets")
    parser.add_argument("--write", action="store_true", help="append new scenarios to scenarios.json")
    args = parser.parse_args()
    if not 1 <= args.per_library <= 20 or not 1 <= args.max_facts <= 10 or not 1 <= args.min_facts <= args.max_facts:
        parser.error("check the ranges of --per-library, --max-facts and --min-facts")

    drafts = mine(args.per_library, args.max_facts, args.min_facts, args.minor)
    existing = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
    known = {s["id"] for s in existing}
    new = [s for s in drafts if s["id"] not in known]

    for s in new:
        print(f"{s['id']:<45} {[f['keywords'][0] for f in s['facts']]}")
    libs = sorted({s["library"] for s in new})
    print(f"\n{len(new)} new scenarios drafted from {len(libs)} libraries: {', '.join(libs)}")
    print(f"({len(existing)} already in scenarios.json)")

    if args.write and new:
        SCENARIOS_FILE.write_text(json.dumps(existing + new, indent=2), encoding="utf-8")
        print("Saved to evals/scenarios.json.")
    elif not args.write:
        print("Dry run only. Add --write to save.")


if __name__ == "__main__":
    main()