# Unit tests for the report guardrails (output parsing and the server-side verdict rules). No DB, no AI.
from app.rag.report import decide_verdict, parse_output

GOOD = """VERDICT: breaks
HEADLINE: Two things break.
FIXES:
- Rename foo to bar. [1]
- none
DETAILS:
More text [1]."""


def test_parse_follows_format():
    p = parse_output(GOOD)
    assert p.ok and p.verdict == "breaks"
    assert p.headline == "Two things break."
    assert p.fixes == ["Rename foo to bar. [1]"]


def test_parse_ignored_format_is_flagged():
    p = parse_output("Sure! Here is what I think...")
    assert not p.ok and p.verdict == "caution"


def test_no_citations_is_unsure():
    assert decide_verdict("safe", False, 1.0, False, False) == "unsure"


def test_safe_across_major_becomes_caution():
    assert decide_verdict("safe", True, 1.0, True, False) == "caution"


def test_safe_with_thin_coverage_becomes_unsure():
    assert decide_verdict("safe", False, 0.1, True, False) == "unsure"


def test_breaks_on_minor_needs_evidence():
    assert decide_verdict("breaks", False, 1.0, True, False) == "caution"
    assert decide_verdict("breaks", False, 1.0, True, True) == "breaks"


def test_breaks_on_major_is_kept():
    assert decide_verdict("breaks", True, 1.0, True, False) == "breaks"