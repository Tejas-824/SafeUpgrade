# Pydantic models: the exact JSON shapes the parsers and API return (also drives /docs).
from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

Ecosystem = Literal["npm", "pypi"]
T = TypeVar("T")


class ParsedDependency(BaseModel):
    ecosystem: Ecosystem
    name: str
    spec: str                 # exactly what the file says, e.g. "^18.2.0"
    version: str | None       # best-guess lower bound as X.Y.Z, None if undeterminable
    kind: Literal["runtime", "dev", "peer", "optional"]
    pinned: bool              # True when the file pins one exact version
    note: str | None = None


class ParseResult(BaseModel):
    ecosystem: Ecosystem
    source_file: str = ""
    dependencies: list[ParsedDependency]
    warnings: list[str] = []


class LibrarySummary(BaseModel):
    ecosystem: Ecosystem
    name: str
    github_repo: str
    release_count: int
    latest_version: str | None


class ReleaseSummary(BaseModel):
    version: str
    title: str | None
    published_at: datetime | None
    source_url: str
    chunk_count: int


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int

class ReportRequest(BaseModel):
    ecosystem: Ecosystem
    library: str = Field(min_length=1, max_length=100)
    from_version: str = Field(pattern=r"^v?\d+\.\d+\.\d+$")
    to_version: str = Field(pattern=r"^v?\d+\.\d+\.\d+$")


class Citation(BaseModel):
    id: int                  # the [n] number used inside the report text
    library: str
    version: str
    heading: str | None
    source_url: str
    content: str             # the exact chunk, shown when the user clicks the citation
    cited: bool              # True if the report actually referenced this source


class ReportResponse(BaseModel):
    library: str
    from_version: str
    to_version: str
    report: str
    citations: list[Citation]    