# SafeUpgrade

**Know what breaks before you upgrade.**

## Why I built it

Upgrading a library can quietly break your app, and the warnings are buried in long release notes. SafeUpgrade reads those notes for you and tells you what to fix, with a link to the original note for every claim.

## How to use it

1. Drop in your `package.json` or `requirements.txt`.
2. Pick the version you want to upgrade to.
3. Get a short report: a verdict (Safe, Caution, Breaks or Not sure), the top things to fix, and the sources behind them.

## How it works

1. **Collect:** twice a month, a scheduled job copies the release notes of 9 popular libraries from GitHub into a database.
2. **Search:** when you ask about an upgrade, it finds only the notes between your current version and the new one.
3. **Write:** an AI writes the report using only those notes, and cites them.
4. **Check:** the server has the final word on the verdict. For example, it never says "Safe" across a major version.
5. **Remember:** finished reports are saved, so asking the same question again is instant and uses no AI.

## How well does it work?

I wrote 46 test upgrades with 150 known breaking-change facts, checked against the real release notes. The score is how many known facts show up in the 8 notes handed to the AI.

| Search method | Found |
|---|---|
| Meaning-based search only | 65.3% |
| Meaning + keyword search | 72.7% |
| Same, ignoring docs and chore notes | **78.7%** |

I also tried a reranker (a second model that re-sorts results). It scored lower and ran slower, so I left it out.

## What it can't do (yet)

- It only knows GitHub release notes. It does not read migration guides, blog posts or your source code.
- Some libraries write thin notes (TypeScript's are mostly links). There it says "Not sure" instead of guessing.
- Across a major version (like pydantic 1 to 2) a short report can miss things, so it adds a warning and a link to the release notes.
- The AI can be wrong. Check the sources before you ship.
- The knowledge base only covers 9 libraries, and it is only as fresh as the last refresh.

## Built with

Python and FastAPI, PostgreSQL with pgvector (Neon), a local bge-small embedding model, Groq for the AI, Next.js with Tailwind, Langfuse for tracing, and GitHub Actions. Everything runs on free tiers. It also has an MCP server, so AI tools like Claude Desktop or Cursor can use the same checks.

## Run it on your computer

```powershell
cd backend
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env   # then fill in DATABASE_URL and LLM_API_KEY
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m app.ingestion.run
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

## Checks that run automatically

Every push runs the backend tests and lint, and builds the frontend. A scheduled job refreshes the release notes, and pull requests that change dependencies get a report comment.