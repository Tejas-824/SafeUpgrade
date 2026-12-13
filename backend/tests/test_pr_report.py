# Offline tests for the pull request report: which upgrades are detected, and that comments cannot ping people.
import json

from app.ci.pr_report import render, upgrades
from app.schemas import Citation, ReportResponse


def _package(deps: dict) -> bytes:
    return json.dumps({"dependencies": deps}).encode()


def test_only_version_increases_are_reported():
    base = _package({"react": "^18.2.0", "vite": "~4.5.0", "left-pad": "1.3.0"})
    head = _package({"react": "^19.0.0", "vite": "~4.5.0", "left-pad": "1.2.0", "next": "^14.0.0"})
    assert list(upgrades("package.json", base, head)) == [("npm", "react", "18.2.0", "19.0.0")]


def test_new_file_has_nothing_to_compare():
    assert list(upgrades("package.json", None, _package({"react": "^19.0.0"}))) == []


def test_render_blocks_mentions_and_lists_sources():
    citation = Citation(
        id=1, library="react", version="19.0.0", heading=None,
        source_url="https://example.com/r", content="x", cited=True,
    )
    report = ReportResponse(
        library="react", from_version="18.2.0", to_version="19.0.0", verdict="breaks",
        headline="Ask @someone", fixes=["Use createRoot [1]"], details="", major_jump=True, citations=[citation],
    )
    text = render(report)
    assert "@someone" not in text
    assert "[1] [react 19.0.0](https://example.com/r)" in text