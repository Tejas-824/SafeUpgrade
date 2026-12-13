# Builds the markdown comment for a pull request: which dependencies were upgraded and what breaks.
# Used by .github/workflows/pr-report.yml. It never fails the PR: problems become notes inside the comment.
import argparse
import subprocess
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from sqlalchemy.exc import SQLAlchemyError

from app.cache.store import QuotaError
from app.db import SessionLocal
from app.errors import DependencyParseError
from app.observability import flush
from app.parsers import parse_dependency_file
from app.parsers.versions import version_key
from app.rag.llm import LLMError
from app.rag.report import build_report
from app.schemas import ReportRequest, ReportResponse

MARKER = "<!-- safeupgrade-report -->"  # lets the workflow find its own comment and update it
MAX_LIBRARIES = 5                       # protects the free AI quota
BADGES = {
    "safe": ":white_check_mark: SAFE",
    "caution": ":warning: CAUTION",
    "breaks": ":x: BREAKS",
    "unsure": ":grey_question: NOT SURE",
}


def _git_bytes(*args: str) -> bytes | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True).stdout
    except subprocess.CalledProcessError:
        return None


def dependency_files(base: str, head: str) -> list[str]:
    """Paths of package.json / requirements*.txt files that this pull request added or changed."""
    out = _git_bytes("diff", "--name-only", "--diff-filter=AM", base, head) or b""
    files = []
    for line in out.decode("utf-8", errors="replace").splitlines():
        name = PurePosixPath(line).name.lower()
        is_dependency_file = name == "package.json" or (name.endswith(".txt") and "requirements" in name)
        if is_dependency_file and "node_modules" not in line:
            files.append(line)
    return files


def upgrades(path: str, base_raw: bytes | None, head_raw: bytes) -> Iterator[tuple[str, str, str, str]]:
    """Yields (ecosystem, name, old_version, new_version) for every dependency whose version went up."""
    if not base_raw:  # a brand-new file has nothing to compare against
        return
    try:
        old = {(d.ecosystem, d.name): d for d in parse_dependency_file(path, base_raw).dependencies}
        new = parse_dependency_file(path, head_raw).dependencies
    except DependencyParseError:
        return
    for dep in new:
        before = old.get((dep.ecosystem, dep.name))
        if before and before.version and dep.version and version_key(dep.version) > version_key(before.version):
            yield dep.ecosystem, dep.name, before.version, dep.version


def _safe(text: str) -> str:
    """Stops AI text from pinging people with @name in a GitHub comment."""
    return text.replace("@", "@\u200b")


def render(report: ReportResponse) -> str:
    lines = [f"### {report.library} {report.from_version} → {report.to_version}  {BADGES[report.verdict]}", ""]
    lines.append(_safe(report.headline))
    if report.note:
        lines += ["", f"> {_safe(report.note)}"]
    if report.fixes:
        lines += ["", "**Fix these first**", *[f"- {_safe(fix)}" for fix in report.fixes]]
    sources = [c for c in report.citations if c.cited and c.source_url]
    if sources:
        lines += ["", "**Sources**", *[f"- [{c.id}] [{c.library} {c.version}]({c.source_url})" for c in sources]]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the upgrade report comment for a pull request.")
    parser.add_argument("--base", required=True, help="commit SHA of the target branch")
    parser.add_argument("--head", required=True, help="commit SHA of the pull request")
    parser.add_argument("--out", required=True, help="where to write the markdown (empty file = nothing to say)")
    args = parser.parse_args()
    out = Path(args.out)

    found: list[tuple[str, str, str, str]] = []
    for path in dependency_files(args.base, args.head):
        head_raw = _git_bytes("show", f"{args.head}:{path}")
        if head_raw is None:
            continue
        for change in upgrades(path, _git_bytes("show", f"{args.base}:{path}"), head_raw):
            if change not in found:
                found.append(change)

    if not found:
        out.write_text("", encoding="utf-8")
        return 0

    sections: list[str] = []
    unknown: list[str] = []
    with SessionLocal() as db:
        for ecosystem, name, old, new in found[:MAX_LIBRARIES]:
            try:
                req = ReportRequest(ecosystem=ecosystem, library=name, from_version=old, to_version=new)
                sections.append(render(build_report(db, req)))
            except LookupError:
                unknown.append(name)
            except (ValueError, QuotaError, LLMError, SQLAlchemyError) as exc:
                db.rollback()
                sections.append(f"### {name} {old} → {new}\n\nCould not check this upgrade: {_safe(str(exc))}")

    notes = []
    if len(found) > MAX_LIBRARIES:
        notes.append(f"{len(found) - MAX_LIBRARIES} more upgrade(s) were not checked (limit: {MAX_LIBRARIES} per pull request).")
    if unknown:
        notes.append(f"Not in the knowledge base yet: {', '.join(unknown)}.")

    body = [
        MARKER, 
        "## SafeUpgrade report", 
        "", 
        *(["\n\n".join(sections)] if sections else []),
        *notes,
    ]
    body.append("\n_Written by an AI from release notes. Check the sources before you merge._")
    out.write_text("\n\n".join(body), encoding="utf-8")
    flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())