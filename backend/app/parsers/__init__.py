# Entry point for parsing uploads: picks the right parser by filename, decodes bytes safely, enforces limits.
import codecs
from pathlib import PurePath

from app.errors import DependencyParseError
from app.parsers.package_json import parse_package_json
from app.parsers.requirements_txt import parse_requirements_txt
from app.schemas import ParseResult

MAX_DEPENDENCIES = 500


def _decode(raw: bytes) -> str:
    # Windows tools often save UTF-16 or UTF-8 with a BOM; handle both instead of crashing.
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DependencyParseError("bad_encoding", "The file is not valid UTF-8 text.") from exc


def parse_dependency_file(filename: str, raw: bytes) -> ParseResult:
    name = PurePath(filename.replace("\\", "/")).name.lower()
    if name == "package.json":
        parser = parse_package_json
    elif name.endswith(".txt") and "requirements" in name:
        parser = parse_requirements_txt
    else:
        raise DependencyParseError("unsupported_file", "Upload a package.json or a requirements.txt file.", 415)
    if not raw.strip():
        raise DependencyParseError("empty_file", "The uploaded file is empty.")

    result = parser(_decode(raw))
    result.source_file = name
    if len(result.dependencies) > MAX_DEPENDENCIES:
        raise DependencyParseError(
            "too_many_dependencies", f"Too many dependencies ({len(result.dependencies)}); the limit is {MAX_DEPENDENCIES}."
        )
    return result