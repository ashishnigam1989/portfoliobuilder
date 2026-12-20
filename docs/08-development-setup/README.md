# Phase 8: Engineering Foundation and Development Setup

**Status:** `In Review` (Pending Phase 8 Engineering Lead Gate Approval)  
**Prerequisites:** Phases 2-7 specifications on `main`. This scaffold implements [`DOC-P7-05` Sec. 5](../07-development-planning/05-Engineering-Workflow-and-Phase-8-Checklist.md) and the layout in [`DOC-P7-02`](../07-development-planning/02-Monorepo-and-Package-Layout.md).  
**Last Updated:** 2026-12-20

## Purpose

Boot a `Next.js` App Router shell, a `FastAPI` process, and an `ARQ` worker against local `PostgreSQL 16` and `Redis 7`, with CI stages 1 and 2. Product behavior stays in Phase 9.

## Deliverables

| Document | ID | Scope |
|---|---|---|
| [`01-Local-Development-Setup.md`](01-Local-Development-Setup.md) | `DOC-P8-01` | Prerequisites, `.env.example`, Compose, Alembic, and the three process commands |
| [`02-Repository-Tooling-and-Module-Layout.md`](02-Repository-Tooling-and-Module-Layout.md) | `DOC-P8-02` | Recorded versions, module layers, import contracts, and the `/_sites` Next.js path |
| [`03-CI-CD-and-Quality-Gates.md`](03-CI-CD-and-Quality-Gates.md) | `DOC-P8-03` | Pull-request jobs for lint, types, boundaries, tests, and image build |

## Gate Exit Criteria

- A clean checkout can follow `DOC-P8-01` to a green `GET /health/ready`.
- CI on the Phase 8 pull request is green.
- `src/` has no product endpoint beyond health, no LLM call, and no payment call.
- Open-question statuses are unchanged.

## Epistemic Notes

Toolchain pins that `DOC-P7-02` left `Proposed` (`uv`, `npm`, Compose images) are the ones this phase installed. `Next.js` 16.5.3 is the recorded semver. `OQ-UX-02`, `OQ-TECH-05`, and `OQ-TECH-06` stay `Open`. The Phase 7 gate checklist in [`docs/07-development-planning/README.md`](../07-development-planning/README.md) is the Engineering Lead sign-off list. This phase does not mark those boxes.
