# The list of libraries whose release notes we ingest. To add one, add a line here and re-run ingestion.
from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    ecosystem: str
    name: str   # npm name, or the canonical lowercase PyPI name
    repo: str   # GitHub "owner/repo" that publishes GitHub Releases
    # Only stable X.Y.Z tags; this also drops monorepo tags like "create-vite@5.2.0" and canaries.
    tag_pattern: str = r"^v?(\d+\.\d+\.\d+)$"


SOURCES: list[Source] = [
    Source("npm", "react", "facebook/react"),
    Source("npm", "next", "vercel/next.js"),
    Source("npm", "vite", "vitejs/vite"),
    Source("npm", "eslint", "eslint/eslint"),
    Source("npm", "typescript", "microsoft/TypeScript"),
    Source("pypi", "pydantic", "pydantic/pydantic"),
    Source("pypi", "fastapi", "fastapi/fastapi"),
    Source("pypi", "requests", "psf/requests"),
    Source("npm", "tailwindcss", "tailwindlabs/tailwindcss"),
]