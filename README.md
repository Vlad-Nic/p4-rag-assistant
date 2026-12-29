# p4-rag-assistant

Project 4: FastAPI RAG assistant that runs on top of the P3 LMS (p3-t2-lms) through its gateway and JWTs.

## Run it (Windows PowerShell, Python 3.12)

Run these from the repo folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --wait
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Health: http://localhost:8000/health
- Swagger: http://localhost:8000/docs (closed when `APP_ENV=production`)

## Check before you push (CI runs the same)

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
```

`ruff format .` fixes the formatting for you. Tests need 80% coverage.

## Where code goes

| Folder | What goes in it |
|---|---|
| `app/api/v1` | Routes. Add new routers in `app/main.py` |
| `app/schemas` | Request and response models |
| `app/services` | Ingestion, chunking, embeddings, retrieval, RAG |
| `app/repositories` | Database and vector store access |
| `app/integrations` | Calls to P3 |
| `app/workers` | Background ingestion |
| `app/core` | Settings, logging, errors, security |

## Documents (M1)

| Route | Who | What |
|---|---|---|
| `POST /api/v1/documents` | ADMIN | Upload a PDF, Markdown, TXT or HTML file (20 MB). 202 = queued, 200 = already uploaded |
| `GET /api/v1/documents/{id}` | ADMIN | Processing status |

- A changed file gets a new row (its own `document_id`) with `version` + 1.
- `app/services/extraction.py` turns a file into `{page, section, text}` parts for M2. See the result
  for any file: `.\.venv\Scripts\python.exe -m scripts.show_extraction <file>`
- Files are stored in `storage/` (not committed, not reachable by URL).

## Shared rules

- Login: use `CurrentPrincipal` or `require_role("ADMIN")` from `app/core/security.py`.
- Database: use `SessionDep`. New tables need a new file in `migrations/versions`, and their module
  imported in `migrations/env.py`. Never edit a merged migration.
- Settings: add them to `app/core/config.py`. Real values go in `.env`, which is never committed.
- Errors: `raise ApiError(415, "UNSUPPORTED_FILE", "...")`. The body matches the P3 services.
- Logs: use `logging.getLogger(__name__)`. Never log tokens, passwords, prompts or document text.
- Packages: pin the version in `requirements.txt` (or `requirements-dev.txt` for test tools).
