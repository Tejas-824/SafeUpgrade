# Parses requirements.txt into dependencies (PyPI ecosystem), tolerating comments, extras and options.
import re

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from app.errors import DependencyParseError
from app.parsers.versions import pypi_min_version
from app.schemas import ParsedDependency, ParseResult

_COMMENT = re.compile(r"(^|\s)#.*$")


def parse_requirements_txt(text: str) -> ParseResult:
    found: dict[str, ParsedDependency] = {}
    warnings: list[str] = []

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = _COMMENT.sub("", raw).split(" --hash")[0].strip()
        if not line:
            continue
        if line.startswith("-"):
            warnings.append(f"Line {lineno}: option '{line.split()[0]}' ignored.")
            continue
        try:
            req = Requirement(line)
        except InvalidRequirement:
            warnings.append(f"Line {lineno}: could not parse '{line[:60]}'.")
            continue

        name = canonicalize_name(req.name)
        if name in found:
            continue
        if req.url:
            version, pinned, note = None, False, "Installed from a URL; version unknown."
        else:
            version, pinned = pypi_min_version(req.specifier)
            note = None if version else "No version constraint in the file; version unknown."
        found[name] = ParsedDependency(
            ecosystem="pypi", name=name, spec=str(req.specifier) or "*",
            version=version, kind="runtime", pinned=pinned, note=note,
        )

    if not found:
        raise DependencyParseError("no_dependencies", "No dependencies were found in this requirements file.")
    return ParseResult(ecosystem="pypi", dependencies=list(found.values()), warnings=warnings)