# Phase 7: Monorepo and Package Layout

**Document ID:** `DOC-P7-02`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md) Sec. 4-5, [`01-Nextjs-Information-Architecture-and-Navigation.md`](../06-ui-ux/01-Nextjs-Information-Architecture-and-Navigation.md), [`01-API-Architecture-and-OpenAPI-Standards.md`](../05-api-design/01-API-Architecture-and-OpenAPI-Standards.md)

---

## 1. Layout Authority

`DOC-P3-02` Sec. 5 is the package blueprint. `DOC-P6-01` is the later App Router tree and adds route groups `(org)` and `(public)` that the Phase 3 sketch folded into other groups. Phase 8 scaffolds the tree in this document, which keeps the Phase 3 backend layout and adopts the Phase 6 frontend tree.

This document is the specification Phase 8 implements. It is not the implementation. No `pyproject.toml`, `package.json`, Dockerfile, or Compose file is added in Phase 7.

---

## 2. Toolchain Pins

These pins are `Proposed` for the Phase 7 gate. They are not new ADRs. If the Engineering Lead replaces one, Phase 8 uses the replacement and updates this section in the same pull request.

| Concern | `Proposed` pin | Bound by | Alternative left unused |
|---|---|---|---|
| Python | `3.12` (minimum `3.12`, `Confirmed` via `ADR-007`) | `ADR-007` | A second backend runtime |
| Python project manager | `uv` with `uv.lock` committed | `DOC-P3-02` Sec. 5 lists `uv` first | Poetry |
| Backend framework | `FastAPI` + `Pydantic v2` with `extra="forbid"` | `ADR-007`, `DOC-P5-01` | A second HTTP framework |
| ORM and migrations | `SQLAlchemy 2.0` async + `asyncpg` + `Alembic` | `ADR-008` | A second migration tree per module |
| Worker | `ARQ` on `Redis 7` | `ADR-008` | Celery, which `DOC-P3-01` already rejected |
| Frontend | `Next.js` TypeScript App Router. Phase 8 records the exact semver in `package.json` and `docs/08-development-setup/`. Phase 7 does not freeze a major version because no ADR names one. | `ADR-007` | Pages Router, a second SPA |
| Frontend package manager | `npm` with `package-lock.json` committed | This document | pnpm or yarn, only if the Phase 7 gate says so before Phase 8 |
| Node typecheck | `tsc` strict | `DOC-P3-06` Sec. 2 | Skipping strict mode |
| Local data plane | Docker Compose, `postgres:16`, `redis:7` | `ADR-008` | Host-installed databases as the documented path |
| Lint | `Ruff`, `Mypy`, `import-linter`, `ESLint` | `DOC-P3-02`, `DOC-P3-06` | A second Python linter in CI |

`OQ-UX-02` (component library), `OQ-TECH-05` (email vendor), and `OQ-TECH-06` (third-party APM) are not pins. Phase 8 does not select them.

---

## 3. Repository Tree Phase 8 Creates

Existing governance files stay at the root. Phase 8 fills the directories that today contain only `.gitkeep`.

```text
portfoliobuilder/
├── src/
│   ├── backend/                                  # Python 3.12 FastAPI monolith and ARQ worker
│   │   ├── pyproject.toml
│   │   ├── uv.lock
│   │   ├── alembic.ini
│   │   ├── migrations/                           # One Alembic tree. First product revision is M1, not M0.
│   │   │   ├── env.py                            # pb_migrator, advisory lock, lock_timeout, statement_timeout
│   │   │   └── versions/
│   │   └── app/
│   │       ├── main.py                           # App factory, lifespan, OpenAPI 3.1
│   │       ├── core/                             # Config, UoW, Redis, security, errors, telemetry, email port
│   │       ├── modules/
│   │       │   ├── audit/
│   │       │   ├── identity/
│   │       │   ├── authorization/
│   │       │   ├── workspace/
│   │       │   ├── organization/
│   │       │   ├── profile/
│   │       │   ├── portfolio/
│   │       │   ├── cms/
│   │       │   ├── templates/
│   │       │   ├── publishing/
│   │       │   ├── resume/
│   │       │   ├── ai/
│   │       │   ├── media/
│   │       │   ├── billing/
│   │       │   ├── analytics/
│   │       │   ├── admin/
│   │       │   └── <each module>/
│   │       │       ├── domain/
│   │       │       ├── application/              # contracts.py, services, commands, queries
│   │       │       ├── infrastructure/           # orm.py, repositories.py, adapters/
│   │       │       └── api/                      # router.py, schemas.py
│   │       └── worker/
│   │           ├── settings.py                   # WorkerSettings, Redis, retries, cron registry
│   │           └── tasks.py                      # Thin wrappers. Domain logic stays in the module.
│   └── frontend/                                 # Next.js App Router. Generated SDK only.
│       ├── package.json
│       ├── package-lock.json
│       ├── next.config.ts
│       └── src/
│           ├── proxy.ts                          # Host class: APP, PATH, SUBDOMAIN, CUSTOM, APEX_REDIRECT
│           ├── app/
│           │   ├── (marketing)/
│           │   ├── (auth)/
│           │   ├── (studio)/
│           │   ├── (org)/
│           │   ├── (admin)/
│           │   └── (public)/_sites/[siteKey]/
│           ├── components/
│           │   ├── studio/
│           │   └── portfolio-templates/          # First-party RSC renderers only
│           └── lib/api-client/                   # openapi.json, schema.d.ts, typed fetchers
├── tests/
│   ├── backend/
│   │   ├── unit/
│   │   ├── integration/
│   │   ├── contract/
│   │   ├── security_isolation/
│   │   ├── ai_guardrails/
│   │   └── publishing_visibility/
│   └── frontend/
│       ├── unit/
│       └── e2e/                                  # Playwright. Phase 10 owns the full UJ suite.
├── infrastructure/
│   ├── docker/
│   │   ├── docker-compose.yml                    # Local PostgreSQL and Redis. Spec in Sec. 6.
│   │   ├── Dockerfile.api                        # api and worker share this image, different commands
│   │   └── Dockerfile.web
│   └── aws/                                      # Empty until Phase 12. No Terraform in Phase 8.
└── scripts/
    ├── export-openapi.sh
    └── check-module-boundaries.sh
```

`authorization` has no `infrastructure/orm.py` tables (`DOC-P5-06`: 0 tables). It may cache decisions in Redis through `core`. It does not gain a private table in Phase 8 or Phase 9.

---

## 4. Backend Package Rules

| Rule | Requirement | Source |
|---|---|---|
| One write owner | A module writes only its own tables. Cross-module reads use the other module's `application/contracts.py`. | `ADR-001`, `DOC-P3-02` Sec. 1 |
| Import direction | Matches the DAG in `DOC-P3-02` Sec. 3. `import-linter` fails CI on a violation. Lower tiers do not import higher tiers. | `NFR-OBS-02` |
| HTTP stays thin | `api/router.py` validates `Pydantic` HTTP models and calls `application/`. It does not call `SQLAlchemy`. | `DOC-P3-02` Sec. 4 |
| Domain stays pure | `domain/` imports neither `FastAPI`, `SQLAlchemy`, `Redis`, nor vendor SDKs. | `DOC-P3-02` Sec. 4 |
| Unit of work | One mutating HTTP command uses one `SqlAlchemyUnitOfWork`. `audit_logs` commits in that transaction. `ARQ` enqueue runs after commit. | `DOC-P3-02` Sec. 6.1 |
| RLS context | The UoW runs `SET LOCAL app.current_workspace_id` and the mode from `DOC-P4-03` on every request and every job. | `ADR-003` |
| Vendor adapters | `OpenAIAdapter` and `AnthropicAdapter` live only under `modules/ai/infrastructure/adapters/`. `RazorpayAdapter` and `StripeAdapter` live only under `modules/billing/infrastructure/adapters/`. | `ADR-010`, `ADR-011` |
| Processes | Three commands, one backend tree: `uvicorn app.main:app`, `arq app.worker.settings.WorkerSettings`, and `alembic` as a one-off migrator. | `ADR-008`, `DOC-P4-06` Sec. 1.1 |

`EmailDeliveryPort` lives in `core` and is implemented in `M0` by a local log adapter. A cloud adapter waits on `OQ-TECH-05`.

OpenTelemetry SDK initialization and redacted JSON logging live in `core` (`DOC-P3-06` Sec. 5). A Sentry or other APM exporter waits on `OQ-TECH-06`.

---

## 5. Frontend Package Rules

The web tier is a client of the HTTP contract. These rules are CI-enforced from `M0` onward (`DOC-P7-04` `FE-BOUNDARY-01`).

1. **Generated SDK only.** Server Components, Route Handlers, and browser mutations import `src/frontend/src/lib/api-client/`. Hand-written `fetch` to `FastAPI` is limited to the generated wrapper. A second client is a review block.
2. **Dependency denylist.** `package.json` must not depend on `pg`, `postgres`, `redis`, `ioredis`, `openai`, `@anthropic-ai/sdk`, `stripe`, or `razorpay`. The browser never sees database URLs, AI keys, or payment secrets (`ADR-007`, `DOC-P3-06` Sec. 3.1).
3. **Cookie split.** Authenticated SDK calls on the APP host forward `__Host-pb_session`. The public SDK used by `(public)` strips `Cookie` and `Authorization` before `GET /api/v1/public/portfolios/resolve` (`DOC-P6-01` Sec. 1).
4. **CSRF.** The tab holds `csrf_token` in memory and sends `X-CSRF-Token` on cookie mutations. The token is not written to `localStorage` (`DOC-P6-01` Sec. 3.2).
5. **Workspace id in the URL is a hint.** Screens call the API with the route `workspaceId`. They treat `404 WORKSPACE_NOT_FOUND` as `SCR-STU-404` and render no foreign fields (`ADR-003`).
6. **Templates are first-party RSC.** `components/portfolio-templates/` renders `ThemeTokensPayloadV1` and slot schemas. It does not execute user HTML, CSS, or scripts (`OQ-TPL-02` stays `Open`; the safe seam is the one in `DOC-P3-02` Sec. 7).
7. **No component library in `M0`.** Markup uses semantic HTML and the token names from `DOC-P6-02` until `OQ-UX-02` is `Confirmed`.

`scripts/export-openapi.sh` exports `openapi.json` from the FastAPI app with a deterministic key order, then `openapi-typescript` writes `schema.d.ts`. CI fails if either file drifts from a fresh export (`API-CONTRACT-01`).

---

## 6. Docker Compose for Local PostgreSQL and Redis

Phase 8 adds `infrastructure/docker/docker-compose.yml` with exactly two required services. Application processes run on the host against those ports in the default Phase 8 loop, which keeps debugger attach simple. An optional Compose profile named `app` may later run `api`, `worker`, and `web`; that profile is not part of the Phase 8 exit criteria.

`Proposed` service contract:

| Service | Image | Host port | Required settings | Health |
|---|---|---|---|---|
| `postgres` | `postgres:16` | `5432` | Database `portfoliobuilder`. Superuser is for local bootstrap only. The app role is `pb_app_rw`, the migrator role is `pb_migrator`, the support role is `pb_support_ro` (`DOC-P4-03`). Passwords come from a gitignored `.env`, documented by `.env.example`. | `pg_isready` |
| `redis` | `redis:7` | `6379` | AOF off for local. No shared production password in the example file. Keyspace prefixes follow `DOC-P4-05`. | `redis-cli PING` |

Local volumes persist under the Compose project name so a restart keeps Alembic state. `docker compose down -v` is the documented reset.

`.env.example` (Phase 8) names every variable and ships empty values. It includes `DATABASE_URL` for `pb_app_rw`, `MIGRATOR_DATABASE_URL` for `pb_migrator`, `REDIS_URL`, `SESSION_SECRET`, `CSRF_SECRET`, and blank `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `RAZORPAY_*`, and `STRIPE_*` placeholders. Blank AI and payment keys are valid in `M0` through `M5`. `M6` tests use a fake `AIGatewayPort`. `M8` tests use fake gateway adapters. Live keys are never committed (`ADR-009` secrets rule).

Compose does not run `Alembic` on container start. Developers and CI run `alembic upgrade head` as an explicit command so a failed migration is visible (`DOC-P4-06` Sec. 1.1).

---

## 7. Image and Runtime Boundary

| Image | Command | Secrets it may receive in cloud | Secrets it must not receive |
|---|---|---|---|
| `Dockerfile.api` as `api` | `uvicorn` | Database, Redis, session, AI, payment, email | Next.js-only public config is irrelevant here |
| `Dockerfile.api` as `worker` | `arq` | Same as `api`, because jobs call the same facades | None beyond what `api` has |
| `Dockerfile.web` | `next start` | API base URL and public platform domain | `DATABASE_URL`, Redis URL, AI keys, payment keys (`DOC-P3-06` Sec. 3.1) |

Phase 8 may add the Dockerfiles so CI can build them. Phase 12 owns ECR, ECS, and OIDC deploy (`DOC-P3-06` Sec. 2 stages 3-5). Phase 8 CI does not deploy.

---

## 8. Module Boundary Lint Contract

`scripts/check-module-boundaries.sh` invokes `import-linter` with one contract: the DAG in `DOC-P3-02` Sec. 3. `core` may be imported by every module. `worker` may import module `application` facades and must not import module `infrastructure` or `api`. `frontend` is outside Python linting and is covered by `FE-BOUNDARY-01`.

A new import edge is a documentation change to `DOC-P3-02` plus this contract in the same PR. Phase 9 feature PRs do not add edges quietly.
