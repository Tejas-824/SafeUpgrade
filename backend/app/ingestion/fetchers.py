# Talks to the GitHub Releases API (free) with retries and clear errors, and filters to usable releases.
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

import httpx

from app.ingestion.sources import Source

GITHUB_API = "https://api.github.com"


class GitHubError(Exception):
    """Any problem fetching from GitHub that should stop ingestion of one library."""

class GitHubPageLimit(GitHubError):
    """GitHub stops listing releases after about 1000 entries (page 10 of 100)."""    


@dataclass
class ReleaseRecord:
    version: str
    major: int
    minor: int
    patch: int
    tag: str
    title: str | None
    body: str
    source_url: str
    published_at: datetime | None


def _get(client: httpx.Client, url: str, params: dict) -> httpx.Response:
    for attempt in range(1, 4):
        try:
            resp = client.get(url, params=params)
        except httpx.TransportError as exc:
            if attempt == 3:
                raise GitHubError(f"Network error talking to GitHub: {exc}") from exc
            time.sleep(2**attempt)
            continue
        if resp.status_code == 404:
            raise GitHubError(f"Repository not found: {url}")
        if resp.status_code in (403, 429) and resp.headers.get("x-ratelimit-remaining") == "0":
            raise GitHubError("GitHub rate limit reached. Set GITHUB_TOKEN in backend/.env or retry later.")
        if resp.status_code >= 500:
            if attempt == 3:
                raise GitHubError(f"GitHub server error {resp.status_code}")
            time.sleep(2**attempt)
            continue
        if resp.status_code == 422:
            raise GitHubPageLimit("GitHub does not return releases beyond this page.")
        if resp.status_code >= 400:
            raise GitHubError(f"GitHub returned {resp.status_code} for {url}")
        return resp
    raise GitHubError("GitHub request failed")


def iter_releases(repo: str, token: str | None, max_pages: int, per_page: int = 100) -> Iterator[dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "safeupgrade-ingestion",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(headers=headers, timeout=30, follow_redirects=True) as client:
        for page in range(1, max_pages + 1):
            try:
                batch = _get(client, f"{GITHUB_API}/repos/{repo}/releases", {"per_page": per_page, "page": page}).json()
            except GitHubPageLimit:
                return  # GitHub's cap: everything it will give us has been read
            if not isinstance(batch, list):  # an error payload instead of releases: fail clearly, don't crash
                raise GitHubError(f"Unexpected GitHub response for {repo}: {str(batch)[:150]}")
            if not batch:
                return
            yield from batch
            if len(batch) < per_page:
                return


def to_release_record(source: Source, gh: dict) -> ReleaseRecord | None:
    """Convert one GitHub release into our record, or None if it is a draft/prerelease/non-matching/empty."""
    if gh.get("draft") or gh.get("prerelease"):
        return None
    tag = gh.get("tag_name") or ""
    match = re.match(source.tag_pattern, tag)
    body = (gh.get("body") or "").replace("\x00", "").strip()  # Postgres rejects NUL characters
    if not match or not body:
        return None
    major, minor, patch = (int(part) for part in match.group(1).split("."))
    published = gh.get("published_at")
    return ReleaseRecord(
        version=match.group(1), major=major, minor=minor, patch=patch, tag=tag,
        title=gh.get("name") or None, body=body, source_url=gh.get("html_url") or "",
        published_at=datetime.fromisoformat(published.replace("Z", "+00:00")) if published else None,
    )