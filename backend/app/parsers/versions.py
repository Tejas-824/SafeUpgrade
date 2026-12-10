# Version helpers: turn messy specifiers ("^18.2.0", ">=2,<3") into a plain X.Y.Z lower bound.
import re

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

_STABLE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_PART = r"(\d+|x|X|\*)"
_LOOSE = re.compile(rf"(\d+)(?:\.{_PART})?(?:\.{_PART})?")
_UNRESOLVABLE = ("git", "http", "file:", "link:", "workspace:", "github:", "npm:", "portal:", "patch:")


def parse_stable(version: str) -> tuple[int, int, int] | None:
    """'v1.2.3' -> (1, 2, 3); anything that is not plain X.Y.Z -> None."""
    m = _STABLE.match(version.strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def version_key(version: str) -> tuple[int, int, int]:
    return parse_stable(version) or (0, 0, 0)


def _alternative_min(alternative: str) -> str | None:
    # Skip upper-bound tokens (<2.0.0) and take the first token that contains a number.
    for token in alternative.split():
        if token.startswith("<"):
            continue
        m = _LOOSE.search(token)
        if m:
            parts = [int(p) if p and p.isdigit() else 0 for p in (m.group(1), m.group(2), m.group(3))]
            return f"{parts[0]}.{parts[1]}.{parts[2]}"
    return None


def npm_min_version(spec: str) -> str | None:
    """Lowest version an npm range allows, e.g. '^1.0.0 || ^2.0.0' -> '1.0.0'. None if unresolvable."""
    spec = spec.strip()
    lowered = spec.lower()
    if not spec or lowered.startswith(_UNRESOLVABLE) or "/" in spec:
        return None
    candidates = [v for v in (_alternative_min(alt) for alt in spec.split("||")) if v]
    return min(candidates, key=version_key) if candidates else None


def _normalize_pep440(raw: str) -> str | None:
    try:
        release = (Version(raw).release + (0, 0, 0))[:3]
    except InvalidVersion:
        return None
    return f"{release[0]}.{release[1]}.{release[2]}"


def pypi_min_version(specifiers: SpecifierSet) -> tuple[str | None, bool]:
    """Return (lower bound as X.Y.Z, is_pinned) for a PEP 440 specifier set."""
    lowers: list[str] = []
    for spec in specifiers:
        op, raw = spec.operator, spec.version
        if op in ("==", "===") and not raw.endswith(".*"):
            normalized = _normalize_pep440(raw)
            return (normalized, True) if normalized else (None, False)
        if op in ("==", ">=", ">", "~="):
            normalized = _normalize_pep440(raw.removesuffix(".*"))
            if normalized:
                lowers.append(normalized)
    return (max(lowers, key=version_key), False) if lowers else (None, False)