# Unit tests for the dependency parsers and version logic. No database or network needed.
import json

import pytest

from app.errors import DependencyParseError
from app.parsers import parse_dependency_file
from app.parsers.versions import npm_min_version, parse_stable


@pytest.mark.parametrize(
    "spec,expected",
    [
        ("^18.2.0", "18.2.0"),
        ("~5.4", "5.4.0"),
        (">=1.2.3 <2.0.0", "1.2.3"),
        ("<2.0.0 >=1.0.0", "1.0.0"),
        ("1.x", "1.0.0"),
        ("1.2.3 - 2.0.0", "1.2.3"),
        ("^1.0.0 || ^2.0.0", "1.0.0"),
        ("*", None),
        ("latest", None),
        ("github:user/repo", None),
        ("workspace:*", None),
        ("file:../local", None),
        ("npm:other@1.2.3", None),
    ],
)
def test_npm_min_version(spec, expected):
    assert npm_min_version(spec) == expected


def test_parse_stable():
    assert parse_stable("v1.2.3") == (1, 2, 3)
    assert parse_stable("1.2.3-beta.1") is None


def test_package_json_basic():
    pkg = {
        "dependencies": {"react": "^18.2.0", "left-pad": "1.3.0"},
        "devDependencies": {"typescript": "~5.4", "react": "^17.0.0", "mylib": "workspace:*"},
    }
    result = parse_dependency_file("package.json", json.dumps(pkg).encode())
    by_name = {d.name: d for d in result.dependencies}
    assert result.ecosystem == "npm"
    assert by_name["react"].version == "18.2.0" and by_name["react"].kind == "runtime"  # first section wins
    assert by_name["left-pad"].pinned is True
    assert by_name["typescript"].kind == "dev"
    assert by_name["mylib"].version is None and by_name["mylib"].note


def test_requirements_basic():
    text = (
        "# comment\n"
        "requests==2.31.0\n"
        "pydantic>=2.0,<3  # inline comment\n"
        "uvicorn[standard]~=0.30\n"
        "-r other.txt\n"
        "Django\n"
        "git+https://github.com/x/y.git\n"
        "fastapi @ https://example.com/fastapi.zip\n"
    )
    result = parse_dependency_file("requirements.txt", text.encode())
    by_name = {d.name: d for d in result.dependencies}
    assert by_name["requests"].version == "2.31.0" and by_name["requests"].pinned
    assert by_name["pydantic"].version == "2.0.0" and not by_name["pydantic"].pinned
    assert by_name["uvicorn"].version == "0.30.0"
    assert by_name["django"].version is None
    assert by_name["fastapi"].version is None
    assert len(result.warnings) == 2  # the -r option and the unparsable git+ line


def test_utf16_bom_file_is_decoded():
    raw = json.dumps({"dependencies": {"react": "^18.0.0"}}).encode("utf-16")  # includes a BOM
    assert parse_dependency_file("package.json", raw).dependencies[0].name == "react"


@pytest.mark.parametrize(
    "filename,raw,code",
    [
        ("notes.md", b"hello", "unsupported_file"),
        ("package.json", b"   ", "empty_file"),
        ("package.json", b"{not json", "invalid_json"),
        ("package.json", b"[1, 2]", "invalid_structure"),
        ("package.json", b"{}", "no_dependencies"),
        ("requirements.txt", b"# nothing here\n", "no_dependencies"),
        ("requirements.txt", b"\xff\xfe\xfa\xfb", "bad_encoding"),
    ],
)
def test_errors(filename, raw, code):
    with pytest.raises(DependencyParseError) as exc:
        parse_dependency_file(filename, raw)
    assert exc.value.code == code