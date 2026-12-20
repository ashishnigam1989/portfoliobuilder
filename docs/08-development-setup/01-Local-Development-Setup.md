# Phase 8: Local Development Setup

**Document ID:** `DOC-P8-01`  
**Phase:** Phase 8 - Engineering Foundation and Development Setup  
**Status:** `In Review` (Pending Phase 8 Engineering Lead Gate Approval)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Checklist:** [`DOC-P7-05` Sec. 5](../07-development-planning/05-Engineering-Workflow-and-Phase-8-Checklist.md)

This is the path a clean checkout uses to boot `web`, `api`, and the data plane. Product modules are not part of this setup.

---

## 1. Prerequisites

| Tool | Version used by this scaffold | Notes |
|---|---|---|
| Python | 3.12 | `Confirmed` minimum via `ADR-007` |
| `uv` | Lockfile in `src/backend/uv.lock` | `Proposed` pin from `DOC-P7-02` |
| Node.js | 22 | Runs `Next.js` 16.5.3 |
| npm | Comes with Node.js 22 | `package-lock.json` is committed |
| Docker Compose | v2 | `postgres:16` and `redis:7` only |

---

## 2. Environment File

```bash
cp .env.example .env
```

Fill the empty local passwords and the two database URLs. Use URL-safe passwords, or percent-encode them inside the URLs:

```text
DATABASE_URL=postgresql+asyncpg://pb_app_rw:<PB_APP_RW_PASSWORD>@localhost:5432/portfoliobuilder
MIGRATOR_DATABASE_URL=postgresql+asyncpg://pb_migrator:<PB_MIGRATOR_PASSWORD>@localhost:5432/portfoliobuilder
```

`REDIS_URL` is database 0 (cache). `REDIS_QUEUE_URL` is database 1 (ARQ). Blank `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `RAZORPAY_*`, and `STRIPE_*` values are valid in M0. Do not commit `.env`.

`NEXT_PUBLIC_PLATFORM_DOMAIN` defaults to `portfoliobuilder.example`. That placeholder does not close `OQ-PROD-01`.

---

## 3. Data Plane

From the repository root:

```bash
docker compose --env-file .env -f infrastructure/docker/docker-compose.yml up -d
```

Wait until `postgres` reports healthy via `pg_isready` and `redis` answers `PING`. The first start of an empty volume runs `scripts/bootstrap-db.sh`, which creates `pb_migrator`, `pb_app_rw`, and `pb_support_ro`.

If the volume already existed and the roles are missing, create them explicitly:

```bash
set -a
source .env
set +a
POSTGRES_HOST=localhost PGPASSWORD="$POSTGRES_PASSWORD" bash scripts/bootstrap-db.sh
```

Compose does not run Alembic. Apply the empty baseline yourself:

```bash
cd src/backend
uv sync --all-groups
uv run alembic upgrade head
```

Reset the local database and Redis volume:

```bash
docker compose --env-file .env -f infrastructure/docker/docker-compose.yml down -v
```

Then repeat `up -d` and `alembic upgrade head`.

---

## 4. API, Worker, and Web

Three processes, one backend tree:

```bash
cd src/backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
uv run arq app.worker.settings.WorkerSettings
```

```bash
cd src/frontend
npm ci
npm run dev
```

`GET http://127.0.0.1:8000/health/live` returns `{"status":"alive"}` with no database call. `GET http://127.0.0.1:8000/health/ready` returns HTTP 200 when PostgreSQL accepts `SELECT 1` and both Redis databases answer `PING`.

The web shell is `http://127.0.0.1:3000/`. Public portfolio URLs render an unpublished state until a later milestone. The web process does not receive database, Redis, AI, or payment secrets.

Production-mode web, after `npm run build`:

```bash
npm run start -- --hostname 127.0.0.1 --port 3000
```

---

## 5. Checks

```bash
cd src/backend
uv run ruff check app ../../tests/backend
uv run mypy app
uv run lint-imports
uv run pytest ../../tests/backend
```

```bash
cd src/frontend
npm run lint
npm run typecheck
npm run test:unit
npm run test:e2e
```

`tests/backend/ai_guardrails/` skips until M6. `tests/backend/publishing_visibility/` skips until M4. The skip marker files in those directories are the only reason.
