# Working Model and Definition of Done

**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Last Updated:** 2026-12-19

This document defines how strategic planning (ChatGPT), repository engineering (Cursor and human developers), and Engineering Lead reviews stay synchronized through Git, alongside the mandatory Definition of Done for every project deliverable.

---

## 1. Three-Part Operating Model (ChatGPT + Git + Cursor)

Portfolio Builder uses a disciplined workflow across three environments so context never drifts between product discussions and code execution:

### 1.1 Roles of Each Environment
- **Engineering Lead (Decision Authority):** Approves phase gates, resolves items in `03-Open-Questions-Register.md`, signs off on ADRs, and merges approved Pull Requests.
- **ChatGPT (Discovery, Strategy & Specification Partner):** Assists with product exploration, trade-off analysis, user workflows, PRD/architecture drafting, and review checklists. ChatGPT conversations alone are **not** authoritative until committed to Git.
- **Git Repository (`ashishnigam1989/portfoliobuilder` - Shared Source of Truth):** Holds the authoritative record of `AGENTS.md`, `.cursor/rules/*.mdc`, `01-Architecture-Decision-Log.md`, `03-Open-Questions-Register.md`, phase specs (`docs/00..14/`), and (in Phases 8+) source code and automated tests.
- **Cursor / AI Coding Agents (Execution & Verification Engine):** Reads Git documentation first, authors phase deliverables and code strictly within approved phase boundaries, runs automated verification, and opens clean Pull Requests for review.

### 1.2 Synchronization Loop for Every Phase or Feature
1. **Context Load:** Read `AGENTS.md`, `00-Project-Handoff-Baseline.md`, `01-Architecture-Decision-Log.md`, `03-Open-Questions-Register.md`, and the active phase directory.
2. **Open-Question Check:** Verify whether the requested work touches any `Open` item in `03-Open-Questions-Register.md`. If so, stop and obtain Engineering Lead resolution before assuming an implementation path.
3. **Branch & Isolated Execution:** Create a dedicated feature/phase branch (`cursor/<descriptive-name>`) from `main`, implement the scoped deliverable, and keep documentation and ADRs updated in the same branch.
4. **Verification:** Validate against the Definition of Done below (lint, build, unit/integration/security/AI/publishing tests once code exists in Phases 8+).
5. **Pull Request & Phase Gate Review:** Open a PR summarizing scope, decisions referenced, open questions touched, and verification evidence. Merge to `main` only upon Engineering Lead approval.

### 1.3 Handling Discrepancies
- If an external note or prompt conflicts with a `Confirmed` ADR in Git, highlight the conflict explicitly and confirm with the Engineering Lead whether to supersede the ADR before proceeding.
- Never silently rewrite approved design docs or code contracts without documenting the rationale and updating affected downstream docs.

---

## 2. Definition of Done (DoD)

A phase specification, backend module, API endpoint, database migration, AI workflow, template, or UI feature is **Done** only when **every applicable requirement below is verified**:

### 2.1 Requirements & Governance Checklist
- [ ] **Documented Requirement:** Work maps directly to an approved phase deliverable, PRD requirement, or backlog story in `docs/`.
- [ ] **Acceptance Criteria Met:** All stated functional, UX, and non-functional acceptance criteria are satisfied without unapproved shortcuts.
- [ ] **No Silent Open-Question Assumptions:** Zero items marked `Open` in `03-Open-Questions-Register.md` were guessed or hardcoded; any newly resolved question is updated to `Confirmed` with an ADR/spec reference in the same PR.
- [ ] **Phase Gate Compliance:** Changes stay strictly within the active approved phase (for example, zero application framework code prior to Phase 3 approval and Phase 8 setup).

### 2.2 Architecture, Security & Data Integrity Checklist (Phases 8+)
- [ ] **Modular Monolith Boundaries (`ADR-001`):** Code respects module boundaries (`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, `Audit`) with no unauthorized cross-module coupling.
- [ ] **Server-Side Workspace Authorization (`ADR-003`):** Every read, write, export, media, domain, and AI operation validates user authentication and workspace membership/role permissions on the server.
- [ ] **Canonical Profile Separation (`ADR-004`):** `Professional Profile` remains the structured source of truth; `Portfolio` and `Resume` remain independent presentations without corrupting canonical profile data.
- [ ] **Input Validation & Safe Error Handling:** Server-side schema/type/size validation is enforced at every boundary; error payloads are structured and never leak stack traces, SQL/ORM internals, secrets, or cross-tenant metadata.
- [ ] **Secret & Media Hygiene:** Zero hardcoded secrets; `.env.example` updated if new configuration keys are introduced; media uploads enforce strict MIME/magic-byte/size/visibility checks.

### 2.3 Mandatory Automated Testing Checklist (Phases 8+)
- [ ] **Unit & Integration Tests:** Happy paths, validation failures, and boundary conditions are covered and passing in CI.
- [ ] **Workspace Isolation Negative Tests:** Automated tests explicitly prove User A / Workspace A cannot read, modify, publish, or delete Workspace B resources.
- [ ] **AI Approval & Anti-Fabrication Tests (when AI is in scope):** Automated tests verify the `Existing -> AI Request -> Suggestion -> Reject / Edit / Approve -> Save` state machine, confirming unapproved suggestions never overwrite saved data or publish publicly, and validation guards reject fabricated claims.
- [ ] **Publishing & Domain Visibility Tests (when publishing is in scope):** Automated tests verify draft/unpublished portfolios return non-public responses, published snapshots stay isolated from in-progress draft edits, and custom domains require verified ownership before activation.

### 2.4 Documentation & Review Checklist
- [ ] **Git Documentation Updated:** Affected specs in `docs/00..14/`, `01-Architecture-Decision-Log.md`, and `03-Open-Questions-Register.md` are updated in the same Pull Request.
- [ ] **Code & Security Review:** PR passes CI checks and receives Engineering Lead review sign-off.
