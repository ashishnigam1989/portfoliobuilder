# Phase 8: CI and Quality Gates

**Document ID:** `DOC-P8-03`  
**Phase:** Phase 8 - Engineering Foundation and Development Setup  
**Status:** `In Review` (Pending Phase 8 Engineering Lead Gate Approval)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Workflow:** `.github/workflows/ci.yml`  
**Rule source:** [`DOC-P7-05` Sec. 3](../07-development-planning/05-Engineering-Workflow-and-Phase-8-Checklist.md) and [`DOC-P3-06` Sec. 2](../03-system-architecture/06-AWS-Cloud-Security-and-Observability.md)

Pull requests run stages 1 and 2. Stages 3 through 5 (image publish, staging, production) are absent. The workflow permissions are `contents: read`. It does not push to ECR and it does not apply Terraform.

---

## 1. Stage 1

| Job | Command | Fails when |
|---|---|---|
| `ruff` | `uv run ruff check` | Backend or backend test lint fails |
| `mypy` | `uv run mypy app` | `src/backend/app` typecheck fails |
| `import-linter` | `scripts/check-module-boundaries.sh` | An import breaks `DOC-P3-02` Sec. 3 |
| `eslint and tsc` | `npm run lint` and `npm run typecheck` | Frontend lint or strict TypeScript fails |
| `OpenAPI drift` | `scripts/export-openapi.sh` then `git diff --exit-code` | `openapi.json` or `schema.d.ts` drifts |
| `Frontend denylist` | `scripts/check-frontend-denylist.mjs` | A forbidden package is declared or locked |
| `Secret scan` | `scripts/scan-secrets.sh` | A tracked file matches a live credential pattern |
| `alembic heads` | Bootstrap roles, `upgrade`, `heads`, `check`, `downgrade base`, `upgrade` | More than one head, or ORM metadata drifts |

`alembic heads` uses a `postgres:16` service container. The migrator URL is a CI-only local password, not a cloud secret.

---

## 2. Stage 2

| Job | Suite | Data plane |
|---|---|---|
| `Unit` | `tests/backend/unit`, `tests/frontend/unit` | None. `DOC-P7-04` says unit tests do not use a database. |
| `Integration and contract` | `tests/backend/integration`, `tests/backend/contract` | `postgres:16` and `redis:7`, then `alembic upgrade head` as `pb_migrator` |
| `Isolation` | `tests/backend/security_isolation` | `postgres:16`. Proves `pb_app_rw` cannot `CREATE TABLE`. |
| `AI guardrails` | `tests/backend/ai_guardrails` | Skips while `SKIP_UNTIL_M6` is present |
| `Publishing visibility` | `tests/backend/publishing_visibility` | Skips while `SKIP_UNTIL_M4` is present |
| `Playwright smoke` | `tests/frontend/e2e` | Builds the web app and clicks the shell routes |

The skip jobs exist so the status checks are present from M0. Removing the marker without adding the milestone tests fails the suite.

---

## 3. Images

Job `Docker images` builds `infrastructure/docker/Dockerfile.api` and `infrastructure/docker/Dockerfile.web` and does not push them. The web Dockerfile has no `ARG` for database, Redis, AI, or payment secrets. The api image command is `uvicorn`. The worker uses the same image with `arq app.worker.settings.WorkerSettings`. The web image command is `next start`.

---

## 4. Local Equivalents

```bash
bash scripts/check-module-boundaries.sh
bash scripts/export-openapi.sh
node scripts/check-frontend-denylist.mjs
bash scripts/scan-secrets.sh
```

Backend and frontend test commands are in [`01-Local-Development-Setup.md`](01-Local-Development-Setup.md).
