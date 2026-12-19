# Phase 3: System Architecture Design

**Status:** `Pending Phase Gate`  
**Prerequisites:** Approved Phase 2 Product Requirements (`docs/02-product-requirements/`)

## Purpose
Select and record the concrete application technology stack and define the internal architecture of the Portfolio Builder modular monolith (`ADR-001`), including module contracts, server-side workspace isolation (`ADR-003`), provider-agnostic AI orchestration (`ADR-005`), and multi-mode URL/domain routing (`ADR-006`).

## Expected Deliverables
- `01-Technology-Stack-Evaluation-and-Selection.md` (+ corresponding ADRs in `01-Architecture-Decision-Log.md`)
- `02-Modular-Monolith-Architecture.md` - Module responsibilities, public interfaces, and dependency rules (`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, `Audit`).
- `03-Publishing-Routing-and-Custom-Domains.md` - Path URL, wildcard subdomain, custom domain DNS verification, TLS, and caching design.
- `04-AI-Service-and-Safety-Architecture.md` - Provider adapter, prompt/model versioning, data minimization, anti-fabrication validation, and usage metering.
- `05-Security-Media-and-Observability.md` - Auth/session topology, media upload security, background job execution, and telemetry.

## Gate Exit Criteria
- All `OQ-TECH-*` and Phase-3-targeted architecture questions resolved and approved by the Engineering Lead.
- Required before Phase 4 schema physical types and Phase 8 code scaffolding.
