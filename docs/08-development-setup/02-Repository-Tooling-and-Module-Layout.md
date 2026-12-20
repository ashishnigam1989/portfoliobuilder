# Phase 8: Repository Tooling and Module Layout

**Document ID:** `DOC-P8-02`  
**Phase:** Phase 8 - Engineering Foundation and Development Setup  
**Status:** `In Review` (Pending Phase 8 Engineering Lead Gate Approval)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Layout authority:** [`DOC-P7-02`](../07-development-planning/02-Monorepo-and-Package-Layout.md)

Phase 8 fills the tree from `DOC-P7-02` Sec. 3. It does not add product routers, product tables, provider adapters, or a component library.

---

## 1. Recorded Toolchain

| Concern | Recorded in this phase | Lockfile |
|---|---|---|
| Python | 3.12 | `src/backend/.python-version` |
| Backend project | `uv` | `src/backend/uv.lock` |
| FastAPI | 0.168.3 | `uv.lock` |
| Pydantic | 2.14.4 | `uv.lock` |
| SQLAlchemy | 2.0.59 (`<2.1`, `ADR-008`) | `uv.lock` |
| Alembic | 1.20.1 | `uv.lock` |
| ARQ | 0.28.0 | `uv.lock` |
| Next.js | 16.5.3, TypeScript strict, App Router | `src/frontend/package-lock.json` |
| React | 19.3.1 | `package-lock.json` |
| OpenAPI client | `openapi-typescript` 7.13.0 and `openapi-fetch` 0.17.0 | `package-lock.json` |
| Frontend tests | Vitest 5.1.2 and Playwright 1.66.1 | `package-lock.json` |

`OQ-UX-02`, `OQ-TECH-05`, and `OQ-TECH-06` are not selected. The web `package.json` does not depend on `pg`, `postgres`, `redis`, `ioredis`, `openai`, `@anthropic-ai/sdk`, `stripe`, or `razorpay`.

---

## 2. Backend

`src/backend/app/main.py` mounts only `/health/live` and `/health/ready`.

Each of the 16 modules has `domain/`, `application/`, `infrastructure/`, and `api/`. `authorization` has no `orm.py` and owns no table. Other modules have an empty `orm.py` so Alembic metadata stays empty. `ai` and `billing` keep empty `infrastructure/adapters/` packages. Those packages do not import provider SDKs.

`src/backend/.importlinter` encodes the DAG in `DOC-P3-02` Sec. 3:

- Lower tiers do not import higher tiers.
- A direct import is allowed only on a drawn edge, and only through that module's `application/` package.
- `domain/` does not import FastAPI, SQLAlchemy, Redis, or `core`.
- `api/` does not import SQLAlchemy or `infrastructure/`.
- `worker` may import `application` facades and does not import `infrastructure` or `api`.

`EmailDeliveryPort` is `LogEmailDeliveryAdapter` in `app/core/email.py`. It logs a redacted message and does not call a provider. OpenTelemetry is configured in `app/core/telemetry.py`. An OTLP exporter is attached only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. No Sentry or Datadog exporter is imported.

The worker registers `noop_health_task` only. Named product jobs and crons are listed in `app/worker/tasks.py` and are not scheduled.

---

## 3. Migrations

One Alembic tree lives in `src/backend/migrations/`. `env.py` calls `apply_migration_session_guards`:

- `SET lock_timeout = '5s'`
- `SET statement_timeout = '60s'`
- `SELECT pg_advisory_lock(72040001)`

Revision `0001_m0_empty_baseline` creates no product table. `alembic heads` is that single head.

---

## 4. Frontend

Route groups `(marketing)`, `(auth)`, `(studio)`, `(org)`, `(admin)`, and `(public)` each have a placeholder page.

`Next.js` 16.5.3 treats a folder named `_sites` as a private folder, so it would not be a URL. The routable directory is `src/frontend/src/app/(public)/%5Fsites/[siteKey]/`, which is the documented way to publish the URL `/_sites/[siteKey]`. The page says the portfolio is unpublished and does not call workspace APIs.

`src/frontend/src/proxy.ts` classifies `APP`, `PATH`, `SUBDOMAIN`, `CUSTOM`, and `APEX_REDIRECT`. Public hosts rewrite to the unpublished page and the rewrite drops `Cookie` and `Authorization`. `localhost` is classified as `APP` so the local shell is reachable. Reserved platform paths are not Mode A slugs.

`scripts/export-openapi.sh` writes `src/frontend/src/lib/api-client/openapi.json` and `schema.d.ts`. Studio and public callers use that generated client. The public helper strips `Cookie` and `Authorization` and sets `credentials: "omit"`.

Studio chrome uses semantic HTML and the spacing token names from `DOC-P6-02`. Brand hex values are not set (`OQ-UX-01`). No component library is installed (`OQ-UX-02`).

---

## 5. What This Phase Does Not Contain

`infrastructure/aws/` is an empty placeholder. There is no Terraform, no ECR push, and no deploy workflow. There is no product endpoint under `/api/v1`, no LLM call, and no payment call.
