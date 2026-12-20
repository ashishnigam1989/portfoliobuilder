# Phase 7: Engineering Workflow and Phase 8 Checklist

**Document ID:** `DOC-P7-05`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`04-Working-Model-and-Definition-of-Done.md`](../00-project-management/04-Working-Model-and-Definition-of-Done.md), [`06-AWS-Cloud-Security-and-Observability.md`](../03-system-architecture/06-AWS-Cloud-Security-and-Observability.md) Sec. 2, [`06-Migrations-Partitioning-Retention-and-Compliance.md`](../04-database-design/06-Migrations-Partitioning-Retention-and-Compliance.md) Sec. 1

---

## 1. Branch Convention

Branches start from current `main`.

| Kind | Name | Lifetime |
|---|---|---|
| Phase gate docs | `cursor/phase-<n>-<slug>` | One pull request, then merge |
| Phase 8 scaffold | `cursor/phase-8-foundation-<slug>` | One pull request for `M0`, or a stack of `STY-M0-*` PRs if the diff is too large to review. Each PR still boots. |
| Phase 9 story | `cursor/<story-id-lowercase>-<slug>` example: `cursor/sty-m2-02-profile-crud` | One story |

Rules:

1. One story id per pull request (`DOC-P7-03` Sec. 12). A scaffold PR may list several `STY-M0-*` ids only when they are the Phase 8 checklist items that cannot boot separately.
2. Do not commit to `main` directly.
3. Do not open a Phase 8 or Phase 9 branch until the Phase 7 gate checklist in the Phase 7 README is approved. Merging this planning PR does not approve that checklist by itself; the Engineering Lead marks the checklist.
4. Rebase or merge `main` when the story branch is behind and CI is red for that reason. Do not combine an unrelated story into the conflict resolution.

---

## 2. Pull Request Convention

Title format: `<story id>: <imperative summary>` for code, and `docs(phase-7): ...` for this gate.

The body contains:

| Section | Content |
|---|---|
| Story | Id, milestone, epic |
| Trace | `FR-*`, `UJ-*`, `SCR-*`, `ADR-*` |
| Open questions | Ids touched, each with "status unchanged", or "none" |
| Migration | `none`, `expand`, or `contract` (`Sec. 4`) |
| Tests | Ids from `DOC-P7-04` and the command that ran |
| Screens | `SCR-*` exercised, or "no UI" |
| Risk | Tenant isolation, AI overwrite, or public visibility, if the diff can affect them |

Review blocks:

- A status change to any `OQ-*` item without a dedicated decision from the Engineering Lead in that PR.
- A hardcoded plan cap, price, or provider list that answers an `Open` question.
- Application code in a docs-only phase PR.
- A contract migration in the same release as the expand that added the column (`Sec. 4`).
- A frontend dependency on the denylist in `DOC-P7-02` Sec. 5.
- A cross-module ORM import.

The Engineering Lead merges. Agents do not merge their own phase-gate PRs.

---

## 3. CI Gates

CI is introduced in `STY-M0-06`. Until that PR merges, documentation PRs have no workflow file, which matches this repository at `afc11589`. Phase 7 does not add `.github/workflows/`.

From `M0` onward, every pull request runs stages 1 and 2 from `DOC-P3-06` Sec. 2. Stages 3 through 5 (image publish, staging, production) belong to Phase 12 and are absent from pull-request workflows.

### 3.1 Stage 1, static and boundary

| Job | Fails when |
|---|---|
| `ruff` | Backend lint fails |
| `mypy` | Backend type check fails on `src/backend` |
| `import-linter` | An import violates `DOC-P7-02` Sec. 8 |
| `eslint` and `tsc --noEmit` | Frontend lint or types fail |
| OpenAPI drift | `scripts/export-openapi.sh` output differs from committed `openapi.json` or `schema.d.ts` |
| Frontend denylist | `package.json` names a package in `FE-BOUNDARY-01` |
| Secret scan | A committed credential pattern matches |
| `alembic heads` | More than one head, or ORM metadata drifts from migrations (`alembic check`) |

### 3.2 Stage 2, tests

Jobs use service containers `postgres:16` and `redis:7`, then `alembic upgrade head` as `pb_migrator`, then `pytest` and the frontend unit tests as `pb_app_rw`.

| Job | Suite |
|---|---|
| Unit | `tests/backend/unit`, `tests/frontend/unit` |
| Integration and contract | `tests/backend/integration`, `tests/backend/contract` |
| Isolation | `tests/backend/security_isolation` |
| AI guardrails | `tests/backend/ai_guardrails` (skips cleanly until `M6` adds tests; the job exists from `M0`) |
| Publishing visibility | `tests/backend/publishing_visibility` (same skip rule until `M4`) |
| Playwright smoke | The milestone smoke tagged for merged stories. The full `UJ-*` matrix is Phase 10 and is not required on every PR. |

A skipped guardrail job is allowed only while the directory contains an explicit skip marker added in `M0` and removed by the milestone that owns the suite. Deleting tests to force a skip fails review.

Required GitHub status checks after `M0`: all jobs in this section. Phase 12 adds deploy checks on `main` only.

---

## 4. Expand and Contract Migrations

`DOC-P4-06` Sec. 1 is the rulebook. This section is the pull-request application of that rulebook.

1. **New tables in an empty database are expand.** `M1` and later milestones may add the tables they own in one revision because no running task reads them yet. The revision still sets `lock_timeout` and `statement_timeout` through `env.py`.
2. **A populated table never gains a `NOT NULL` column in one step.** Follow the expand, backfill, validate-constraint sequence in `DOC-P4-06` Sec. 1.2. Expand and contract are different pull requests and different releases.
3. **Indexes use `CREATE INDEX CONCURRENTLY`** inside an autocommit block. They are not created inside the transactional migration that also rewrites rows.
4. **Foreign keys and checks land as `NOT VALID`, then `VALIDATE CONSTRAINT`.**
5. **Renames are new columns.** The old name drops only after a release that no longer maps it in SQLAlchemy.
6. **Drops wait one release.** The PR that removes the ORM attribute does not drop the column. The following release drops it.
7. **Enums stay check constraints.** New values follow the `NOT VALID` check swap in `DOC-P4-06` Sec. 1.2. PostgreSQL `ENUM` types are not used (`DOC-P4-01`).
8. **Downgrade.** Every expand revision implements `downgrade()` and CI runs down one revision and back up. Contract revisions that destroy data document a forward-fix instead of a fake downgrade, and they require Engineering Lead approval in the PR body.
9. **One head.** Conflicting story branches rebase migrations. Two heads fail CI.
10. **Who runs Alembic.** Local developers and CI run it as a command. Production runs it as a one-off `pb_migrator` task before ECS rolls the new tasks (`DOC-P4-06` Sec. 1.1). The API process does not migrate on startup.

Partition maintenance for `audit_logs`, `ai_usage_ledger`, and `analytics_events` is implemented with the milestone that creates the table (`M1`, `M6`, `M10`). The cron function is the one in `DOC-P4-06` Sec. 2.2.

---

## 5. Phase 8 Scaffolding Checklist

Phase 8 executes this list. Phase 7 does not. Checking a box here in Phase 7 would be false; the boxes stay open until the Phase 8 PR evidence exists.

### 5.1 Repository skeleton

- [x] Create the tree in `DOC-P7-02` Sec. 3, including all 16 module packages with the four layers.
- [x] Add `pyproject.toml` and `uv.lock` for Python `3.12`, FastAPI, Pydantic v2, SQLAlchemy 2.0, asyncpg, Alembic, ARQ, Ruff, Mypy, import-linter, and Pytest.
- [x] Add `package.json` and `package-lock.json` for Next.js (semver recorded in `docs/08-development-setup/`), TypeScript strict, ESLint, and `openapi-typescript`.
- [x] Confirm the frontend denylist is clear.
- [x] Add `import-linter` contracts that match `DOC-P3-02` Sec. 3.
- [x] Leave `infrastructure/aws/` empty.

### 5.2 Local data plane

- [x] Add `infrastructure/docker/docker-compose.yml` with `postgres:16` and `redis:7` as specified in `DOC-P7-02` Sec. 6.
- [x] Create roles `pb_migrator`, `pb_app_rw`, and `pb_support_ro`.
- [x] Add `.env.example` with empty secrets and document the bootstrap commands in `docs/08-development-setup/01-Local-Development-Setup.md`.
- [x] Confirm `docker compose down -v` plus the bootstrap commands yields a ready database.

### 5.3 Backend boot

- [x] App factory mounts only `/health/live` and `/health/ready`.
- [x] Alembic `env.py` sets the advisory lock, `lock_timeout = 5s`, and `statement_timeout = 60s`.
- [x] The only revision is an empty baseline. Product tables wait for `M1`.
- [x] `arq` boots and runs a no-op task.
- [x] `EmailDeliveryPort` log adapter and OpenTelemetry plus redacted JSON logging exist. No SES account and no third-party APM.

### 5.4 Frontend boot

- [x] Route groups `(marketing)`, `(auth)`, `(studio)`, `(org)`, `(admin)`, and `(public)` exist with placeholder pages.
- [x] `proxy.ts` classifies hosts and is unit-tested.
- [x] `scripts/export-openapi.sh` writes `openapi.json` and `schema.d.ts` from the health-only API.
- [x] Public client helper strips `Cookie` and `Authorization`.
- [x] No component library package is installed (`OQ-UX-02`).

### 5.5 CI and images

- [x] Pull-request workflow runs every job in Sec. 3.1 and Sec. 3.2.
- [x] `Dockerfile.api` and `Dockerfile.web` build. The web image has no database or provider secrets in its build args.
- [x] No deploy workflow, no ECR push, no Terraform apply.

### 5.6 Phase 8 exit

- [x] A reviewer follows `docs/08-development-setup/01-Local-Development-Setup.md` from a clean checkout and reaches a green `/health/ready`.
- [ ] CI on the Phase 8 PR is green.
- [x] `src/` contains no product endpoint beyond health, no LLM call, and no payment call.
- [x] Open-question register statuses are unchanged.

Phase 8 writes the three documents already named in `docs/08-development-setup/README.md` (`01` local setup, `02` tooling and module layout, `03` CI gates) and points them at this checklist rather than inventing a second layout.

---

## 6. Phase 9 PR Rhythm

After Phase 8 merges:

1. Take the next unblocked story in `DOC-P7-03`. Respect the parallel exception for `M5` in `DOC-P7-01` Sec. 2.
2. Open the branch from `main`.
3. Implement the story, tests, and, when needed, one expand migration.
4. Update `docs/09-implementation/` with a short note: story id, migration revision id, and any deviation from this plan. A deviation that changes module ownership or milestone order requires an ADR or an update to `DOC-P7-01` in the same PR, approved by the Engineering Lead.
5. Open the PR using Sec. 2. Fix CI. Wait for review.

Do not start `STY-M8-*`, `STY-M9-*`, `STY-M10-*`, or `STY-M11-*` while the epic entry condition in `DOC-P7-03` Sec. 2 is unmet.
