# Splits one release's markdown into small chunks by heading, so each chunk is one focused, citable idea.
# Every chunk starts with "<library> <version>" so it is self-describing when retrieved alone.
import re
from dataclasses import dataclass

MAX_CHARS = 1200  # roughly 300 tokens: safely under bge-small's 512-token input limit
MIN_CHARS = 200   # tiny sections get merged with the next one
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")


@dataclass
class TextChunk:
    index: int
    heading: str | None
    content: str


def _sections(body: str) -> list[tuple[str | None, str]]:
    sections: list[tuple[str | None, str]] = []
    heading: str | None = None
    buf: list[str] = []
    in_fence = False
    for line in body.replace("\r\n", "\n").split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence  # '#' inside code blocks is a comment, not a heading
        m = None if in_fence else _HEADING.match(line)
        if m:
            text = "\n".join(buf).strip()
            if text:
                sections.append((heading, text))
            buf, heading = [line], m.group(1)
        else:
            buf.append(line)
    text = "\n".join(buf).strip()
    if text:
        sections.append((heading, text))
    return sections


def _hard_wrap(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]
    out: list[str] = []
    cur = ""
    for line in text.split("\n"):
        while len(line) > limit:  # a single enormous line
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:limit])
            line = line[limit:]
        if cur and len(cur) + len(line) + 1 > limit:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out


def _split_long(text: str, limit: int) -> list[str]:
    pieces: list[str] = []
    cur = ""
    for para in re.split(r"\n\s*\n", text):
        for part in _hard_wrap(para, limit):
            if cur and len(cur) + len(part) + 2 > limit:
                pieces.append(cur)
                cur = part
            else:
                cur = f"{cur}\n\n{part}" if cur else part
    if cur:
        pieces.append(cur)
    return pieces


def split_release(library: str, version: str, body: str) -> list[TextChunk]:
    pieces: list[tuple[str | None, str]] = []
    for heading, text in _sections(body):
        pieces.extend((heading, part) for part in _split_long(text, MAX_CHARS))

    merged: list[tuple[str | None, str]] = []
    for heading, text in pieces:
        if merged and len(merged[-1][1]) < MIN_CHARS and len(merged[-1][1]) + len(text) + 2 <= MAX_CHARS:
            merged[-1] = (merged[-1][0], f"{merged[-1][1]}\n\n{text}")
        else:
            merged.append((heading, text))

    return [
        TextChunk(index=i, heading=heading, content=f"{library} {version}\n{text}")
        for i, (heading, text) in enumerate(merged)
    ]