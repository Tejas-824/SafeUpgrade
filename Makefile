# Local command shortcuts for Windows PowerShell (run `make <target>` from the repo root).
# RECIPEPREFIX lets us indent recipes with ">" so copy-paste never breaks on tabs vs spaces.
.RECIPEPREFIX := >
SHELL := powershell.exe
.SHELLFLAGS := -NoProfile -Command
PY := .venv/Scripts/python.exe

.PHONY: setup env migrate ingest ingest-one api test lint

setup:
> cd backend; py -m venv .venv; $(PY) -m pip install --upgrade pip; $(PY) -m pip install -r requirements.txt

env:
> cd backend; if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created backend/.env - edit it now." } else { Write-Host ".env already exists." }

migrate:
> cd backend; $(PY) -m alembic upgrade head

ingest:
> cd backend; $(PY) -m app.ingestion.run

ingest-one:
> cd backend; $(PY) -m app.ingestion.run --only $(LIB)

api:
> cd backend; $(PY) -m uvicorn app.main:app --reload --port 8000

test:
> cd backend; $(PY) -m pytest -q

lint:
> cd backend; $(PY) -m ruff check app tests