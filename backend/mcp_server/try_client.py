# Test client: starts the MCP server as a subprocess over stdio and calls each tool, the way Claude Desktop would.
# The server's log goes to backend/mcp_server.log and is printed at the end, so a hang can be diagnosed.
# Usage: python -m mcp_server.try_client [--with-ai]   (--with-ai also calls compare_versions, which can use AI quota)
import asyncio
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BACKEND = Path(__file__).resolve().parents[1]
LOG = BACKEND / "mcp_server.log"
SAMPLE = json.dumps({"dependencies": {"react": "^17.0.2"}, "devDependencies": {"vite": "~4.5.0"}})


async def call(session: ClientSession, name: str, args: dict) -> dict:
    # A hang now fails with a timeout error after 60 seconds instead of waiting forever.
    result = await session.call_tool(name, args, read_timeout_seconds=timedelta(seconds=60))
    text = result.content[0].text if result.content else ""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}


async def main() -> None:
    env = {**os.environ, "SAFEUPGRADE_DEBUG": "1", "PYTHONUNBUFFERED": "1"}
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"], cwd=str(BACKEND), env=env)
    with open(LOG, "w", encoding="utf-8") as errlog:
        async with stdio_client(params, errlog=errlog) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools = await session.list_tools()
                print("TOOLS:", [t.name for t in tools.tools])

                parsed = await call(session, "parse_dependencies", {"filename": "package.json", "content": SAMPLE})
                print("\nparse_dependencies:", [(d["name"], d["version"]) for d in parsed.get("dependencies", [])] or parsed)

                notes = await call(session, "get_changelog", {"ecosystem": "npm", "library": "react", "version": "19.0.0"})
                print("\nget_changelog:", notes.get("source_url") or notes, "|", str(notes.get("notes", ""))[:150].replace("\n", " "))

                found = await call(
                    session, "search_release_notes",
                    {"ecosystem": "npm", "library": "react", "from_version": "18.2.0", "to_version": "19.0.0", "top_k": 3},
                )
                print("\nsearch_release_notes:", [(r["version"], r["heading"]) for r in found.get("results", [])] or found)

                bad = await call(session, "compare_versions", {"ecosystem": "npm", "library": "react", "from_version": "19.0.0", "to_version": "18.2.0"})
                print("\nreversed versions ->", bad)

                if "--with-ai" in sys.argv:
                    report = await call(session, "compare_versions", {"ecosystem": "npm", "library": "react", "from_version": "18.2.0", "to_version": "19.0.0"})
                    print("\ncompare_versions:", report.get("verdict"), "|", report.get("headline"), "| cached:", report.get("cached"))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    finally:
        if LOG.exists():
            print("\n--- server log (last 60 lines) ---")
            print("\n".join(LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]))