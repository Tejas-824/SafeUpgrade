# Parses package.json into a list of dependencies (npm ecosystem). Pure function, no DB, easy to test.
import json
import re

from app.errors import DependencyParseError
from app.parsers.versions import npm_min_version
from app.schemas import ParsedDependency, ParseResult

_SECTIONS = {
    "dependencies": "runtime",
    "devDependencies": "dev",
    "peerDependencies": "peer",
    "optionalDependencies": "optional",
}
_EXACT = re.compile(r"^v?\d+\.\d+\.\d+$")


def parse_package_json(text: str) -> ParseResult:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DependencyParseError(
            "invalid_json", f"package.json is not valid JSON (line {exc.lineno}, column {exc.colno})."
        ) from exc
    if not isinstance(data, dict):
        raise DependencyParseError("invalid_structure", "package.json must contain a JSON object at the top level.")

    found: dict[str, ParsedDependency] = {}
    warnings: list[str] = []
    for section, kind in _SECTIONS.items():
        block = data.get(section)
        if block is None:
            continue
        if not isinstance(block, dict):
            warnings.append(f'"{section}" should be an object; skipped.')
            continue
        for name, spec in block.items():
            if not isinstance(spec, str):
                warnings.append(f'"{name}" in {section} has a non-text version; skipped.')
                continue
            if name in found:  # same package in two sections: keep the first (runtime wins)
                continue
            version = npm_min_version(spec)
            found[name] = ParsedDependency(
                ecosystem="npm",
                name=name,
                spec=spec,
                version=version,
                kind=kind,
                pinned=bool(_EXACT.match(spec.strip())),
                note=None if version else "Version could not be determined from this specifier.",
            )

    if not found:
        raise DependencyParseError("no_dependencies", "No dependencies were found in this package.json.")
    return ParseResult(ecosystem="npm", dependencies=list(found.values()), warnings=warnings)