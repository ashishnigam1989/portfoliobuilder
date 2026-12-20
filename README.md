# Portfolio Builder

**AI-powered career development and professional identity platform for individuals (B2C) and organizations (B2B).**

Portfolio Builder enables students, freshers, working professionals, software developers, designers, freelancers, consultants, business owners, and organizations to maintain a single structured **Professional Profile** throughout their career and generate tailored **Portfolios** and **Resumes** from that shared source of truth.

---

## Core Domain Architecture

Portfolio Builder separates canonical career data from visual and document presentations:

```text
User (Authenticated Identity)
  └── Workspace (Server-Side Ownership, Tenancy & Authorization Boundary)
        ├── Professional Profile (Single Structured Source of Truth)
        │     ├── Headline, Bio & Contact Details
        │     ├── Work Experience & Education
        │     ├── Skills, Projects, Certifications & Achievements
        │     └── Social & Professional Links
        │
        ├── Portfolios (Visual Web Presentations via Versioned Templates)
        │     ├── Path URL:        platform.com/username
        │     ├── Platform Subdomain: username.platform.com
        │     └── Custom Domain:   www.username.com
        │
        └── Resumes (Role-Specific Document Presentations & Version History)
```

---

## Confirmed Architectural Principles

All architectural commitments are formally recorded in [`docs/00-project-management/01-Architecture-Decision-Log.md`](docs/00-project-management/01-Architecture-Decision-Log.md):

- **Modular Monolith Starting Architecture (`ADR-001`):** Deployed initially as a single modular monolith with strict internal boundaries (`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, `Audit`) rather than premature microservices.
- **Greenfield Baseline (`ADR-002`):** Initialized cleanly as a greenfield SaaS repository in `ashishnigam1989/portfoliobuilder` (skipping legacy intern CMS code by Engineering Lead decision on 2026-12-19).
- **Confirmed Stack (`ADR-007`..`ADR-011`):** `Next.js` and `FastAPI` with `PostgreSQL`, `Redis`, and `ARQ`. Local commands are in [`docs/08-development-setup/01-Local-Development-Setup.md`](docs/08-development-setup/01-Local-Development-Setup.md).
- **Server-Side Workspace Isolation (`ADR-003`):** `Workspace` is the mandatory ownership and authorization boundary enforced server-side across every API, database query, background job, media asset, and AI request.
- **Source-of-Truth Separation (`ADR-004`):** `Professional Profile` holds canonical structured career facts; `Portfolio` and `Resume` are independent, configurable, versioned presentations of those facts.
- **Safe Day-One AI Assistance (`ADR-005`):** AI capabilities operate behind a provider-agnostic service abstraction. Every AI output is presented strictly as a suggestion (`Reject`, `Edit`, or `Approve`), never silently overwrites user data, and never fabricates qualifications, experience, or achievements.
- **Multi-Mode Portfolio Publishing (`ADR-006`):** First-class support for path-based URLs, platform subdomains, and verified custom domains with draft/published snapshot isolation.

---

## Repository Structure

```text
portfoliobuilder/
├── AGENTS.md                          # Mandatory governance & instructions for AI agents and contributors
├── README.md                          # Executive overview and repository navigation
├── .cursor/
│   └── rules/                         # Always-applied Cursor guardrails (00..04 .mdc rules)
├── docs/
│   ├── 00-project-management/         # Handoff baseline, ADRs, delivery roadmap, open questions, DoD
│   ├── 01-existing-system-analysis/   # Greenfield baseline closure record (ADR-002)
│   ├── 02-product-requirements/       # Phase 2: PRD, roles, user journeys, MVP scope
│   ├── 03-system-architecture/        # Phase 3: Tech stack selection & modular monolith design
│   ├── 04-database-design/            # Phase 4: Logical & physical schema, tenancy & indexing
│   ├── 05-api-design/                 # Phase 5: API contracts, auth scopes, AI & domain workflows
│   ├── 06-ui-ux/                      # Phase 6: Information architecture, wireframes, editor UX
│   ├── 07-development-planning/       # Phase 7: Epics, sprint backlog, sequencing & test matrix
│   ├── 08-development-setup/          # Phase 8: Local dev setup, CI/CD, linting, environment config
│   ├── 09-implementation/             # Phase 9: Module implementation notes & engineering logs
│   ├── 10-testing/                    # Phase 10: Unit, integration, tenant-isolation & AI safety QA
│   ├── 11-uat/                        # Phase 11: User acceptance test plans & sign-off records
│   ├── 12-deployment/                 # Phase 12: Production infrastructure, DNS/TLS & release runbooks
│   ├── 13-operations/                 # Phase 13: Monitoring, SLOs, incident response & quota tuning
│   └── 14-handover/                   # Phase 14: Contributor onboarding & system handover package
├── src/                               # Next.js App Router shell and FastAPI modular monolith
├── tests/                             # Backend and frontend tests, including health and host classification
├── infrastructure/                    # Local Compose data plane and api/web Dockerfiles
└── scripts/                           # OpenAPI export, role bootstrap, boundary and secret checks
```

---

## Current Project Status

Phase status lives in [`docs/00-project-management/02-Delivery-Roadmap-and-Gates.md`](docs/00-project-management/02-Delivery-Roadmap-and-Gates.md). Phases 0-4 are merged. Phases 5-8 are in review. Open questions stay in [`docs/00-project-management/03-Open-Questions-Register.md`](docs/00-project-management/03-Open-Questions-Register.md).

## Local Development

Follow [`docs/08-development-setup/01-Local-Development-Setup.md`](docs/08-development-setup/01-Local-Development-Setup.md).

```bash
cp .env.example .env
docker compose --env-file .env -f infrastructure/docker/docker-compose.yml up -d
cd src/backend && uv sync --all-groups && uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`GET /health/live` and `GET /health/ready` are the only HTTP routes. The web shell is `cd src/frontend && npm ci && npm run dev`.

---

## Working With This Repository

1. Start with [`AGENTS.md`](AGENTS.md) for mandatory reading order, epistemic tags (`Confirmed`, `Proposed`, `Verified`, `Inferred`, `Open`, `Future`), and phase gate rules.
2. Review [`docs/00-project-management/00-Project-Handoff-Baseline.md`](docs/00-project-management/00-Project-Handoff-Baseline.md) for the consolidated product and engineering baseline.
3. Check [`docs/00-project-management/03-Open-Questions-Register.md`](docs/00-project-management/03-Open-Questions-Register.md) before making product, technology stack, billing, or infrastructure decisions. Items marked `Open` require explicit Engineering Lead approval.
