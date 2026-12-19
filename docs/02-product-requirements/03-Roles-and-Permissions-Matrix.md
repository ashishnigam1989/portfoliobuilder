# Phase 2: Roles, Permissions, and Server-Side Authorization Matrix

**Document ID:** `DOC-P2-03`  
**Phase:** Phase 2 - Product Discovery & Detailed Requirements  
**Status:** `Proposed` (Submitted for Phase 2 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-003`](../00-project-management/01-Architecture-Decision-Log.md#adr-003-workspace-as-server-side-ownership-and-authorization-boundary), [`.cursor/rules/03-security-rules.mdc`](../../.cursor/rules/03-security-rules.mdc), [`01-Product-Requirements-Document.md`](01-Product-Requirements-Document.md)

---

## 1. Non-Negotiable Authorization Principles (`Confirmed` via `ADR-003`)

Every API endpoint, server action, database query, background worker, webhook handler, media delivery route, export pipeline, and AI request in Portfolio Builder must enforce five mandatory authorization invariants:

1. **Workspace Is the Primary Security Boundary (`Confirmed`):** Every tenant-owned domain record (`ProfessionalProfile`, `Portfolio`, `PublishedVersion`, `DomainMapping`, `Resume`, `ResumeVersion`, `MediaAsset`, `AISuggestion`, `AIUsage`) carries an immutable or server-governed `workspaceId` foreign key.
2. **Server-Side Verification Only (`Confirmed`):** Client-supplied `workspaceId`, `organizationId`, `userId`, or role claims in URLs, headers, cookies, or JSON bodies are untrusted inputs. The `Authorization` module must resolve the authenticated `User` session and verify active membership and role permissions in persistent server state on every operation.
3. **Default-Deny & Non-Enumerating Failures (`Confirmed`):** Any action not explicitly granted in this matrix is denied. Cross-workspace probes must fail without leaking internal resource existence, owner emails, or draft contents.
4. **Strict Separation of Tenant vs Platform Privileges (`Confirmed`):** `Platform Administrator` and `Support Administrator` operate in dedicated administrative scopes and never silently impersonate or overwrite user career facts during normal application usage.
5. **Mandatory Auditability (`Confirmed`):** All role grants/revocations, workspace deletions, domain verifications, public suspensions, and privileged administrative/support reads emit immutable `AuditLog` entries (`FR-AUD-01`).

---

## 2. Canonical Role Taxonomy and Scope Hierarchy

Roles are partitioned into four non-overlapping authorization scopes so B2C personal workspaces, B2B institutional programs, platform operations, and public portfolio visitors remain cleanly separated.

### 2.1 Tenant `Workspace` Roles

| Role Key | Display Name | Epistemic Status | Scope & Purpose |
|---|---|---|---|
| `WS_OWNER` | **Workspace Owner** | `Confirmed` (`ADR-003`) | Primary owner of a personal or dedicated workspace. Full control over `ProfessionalProfile`, `Portfolios`, `Resumes`, `AISuggestions`, `MediaAssets`, `DomainMappings`, workspace export, and workspace deletion. Default role assigned to self-serve B2C users (`FR-WS-01`). |
| `WS_EDITOR` | **Workspace Collaborator / Editor** | `Proposed` (`Conditional on OQ-WS-04`) | Invited collaborator authorized to edit draft profile/portfolio/resume content and trigger AI suggestions, **excluding** destructive workspace deletion, billing mutations, or ownership transfer. |
| `WS_REVIEWER` | **Workspace Reviewer / Coach** | `Proposed` (`Conditional on OQ-WS-04`) | Read-and-comment access to draft `ProfessionalProfile`, `Portfolio` previews, and `Resumes` (for mentors or career coaches). Cannot mutate canonical facts, approve AI changes, bind domains, or publish/unpublish. |

### 2.2 B2B `Organization` Roles

| Role Key | Display Name | Epistemic Status | Scope & Purpose |
|---|---|---|---|
| `ORG_ADMIN` | **Organization Administrator** | `Proposed` (`OQ-B2B-01..04`) | Institutional administrator (university career office, bootcamp, or company ops). Manages org settings, cohorts, member invitations/offboarding, institutional branding/templates, shared B2B billing, and aggregate readiness analytics. Does **not** silently rewrite a member's personal career facts (`OQ-B2B-01`). |
| `ORG_REVIEWER` | **Organization Cohort Reviewer** | `Proposed` (`OQ-B2B-02`) | Placement coordinator or assigned faculty/coach scoped to specific cohorts. Can view authorized cohort member readiness, inspect submitted draft previews, and record structured review feedback/approval status. |
| `ORG_MEMBER` | **Organization Affiliated Member** | `Proposed` (`OQ-B2B-01..04`) | Student, trainee, or employee participating in an organizational cohort while holding `WS_OWNER` (or governed authoring rights per `OQ-B2B-01`) over their career profile and presentations. |

### 2.3 Platform Operations Roles (Global Internal Staff Only)

| Role Key | Display Name | Epistemic Status | Scope & Purpose |
|---|---|---|---|
| `PLATFORM_ADMIN` | **Platform Administrator** | `Confirmed` (`ADR-003`) | Manages global `Templates` catalog, reserved slug/subdomain lists, abuse moderation / emergency portfolio takedowns, and platform-level operational configuration. Every action is immutably audited. |
| `SUPPORT_ADMIN` | **Support Administrator** | `Confirmed` (`ADR-003`) | Read-scoped troubleshooting role for customer support engineers. Can inspect workspace metadata, publishing state, DNS challenge status, and sanitized job/AI telemetry tied to a support ticket; **cannot** edit user profiles, portfolios, or resumes. Every read/diagnostic session is audited. |

### 2.4 External / Unauthenticated Visitor Contexts

| Context Key | Display Name | Epistemic Status | Scope & Purpose |
|---|---|---|---|
| `PUBLIC_VISITOR` | **Anonymous Public Visitor** | `Confirmed` (`ADR-006`) | Any unauthenticated caller resolving `platform.com/username`, `username.platform.com`, or verified `www.username.com`. Restricted strictly to reading active `PublishedVersion` snapshots and their referenced public media assets. |
| `SHARED_LINK_VIEWER` | **Token / Passphrase Viewer** | `Proposed` (`Conditional on OQ-PUB-05`) | External recruiter/client holding a valid workspace-issued capability token or server-verified passphrase for an unlisted portfolio or resume view. |

---

## 3. Comprehensive Server-Side Resource-Action Permission Matrix

### Legend
- **`ALLOW`:** Permitted when authenticated session holds active role for the target scope (`Confirmed` / `Proposed` baseline).
- **`ALLOW (Audited)`:** Permitted only with mandatory `AuditLog` entry (and reason/ticket metadata for admin/support roles).
- **`CONDITIONAL`:** Architectural hook supported; exact activation governed by linked `OQ-*` decision.
- **`DENY`:** Strictly rejected server-side (`401`/`403`/`404`).

| Domain & Action | `PUBLIC_VISITOR` | `WS_REVIEWER` (`OQ-WS-04`) | `WS_EDITOR` (`OQ-WS-04`) | `WS_OWNER` | `ORG_REVIEWER` (`OQ-B2B-02`) | `ORG_ADMIN` (`OQ-B2B-02`) | `SUPPORT_ADMIN` | `PLATFORM_ADMIN` |
|---|---|---|---|---|---|---|---|---|
| **Workspace Lifecycle** | | | | | | | | |
| View workspace dashboard & metadata | `DENY` | `CONDITIONAL` (Scoped) | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` (Cohort) | `CONDITIONAL` (Org Aggregate) | `ALLOW (Audited)` | `ALLOW (Audited)` |
| Update workspace general settings | `DENY` | `DENY` | `DENY` | `ALLOW` | `DENY` | `DENY` (Personal WS) | `DENY` | `DENY` |
| Invite / revoke workspace collaborators | `DENY` | `DENY` | `DENY` | `CONDITIONAL` (`OQ-WS-04`) | `DENY` | `CONDITIONAL` (Org WS) | `DENY` | `DENY` |
| Export portable workspace data | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` | `DENY` | `DENY` | `DENY` | `DENY` |
| Archive / delete workspace | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` | `DENY` | `DENY` (Personal WS) | `DENY` | `DENY` (Suspend only) |
| **Professional Profile (`ADR-004`)** | | | | | | | | |
| Read draft `ProfessionalProfile` entities | `DENY` | `CONDITIONAL` | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` (Opt-in/Cohort) | `CONDITIONAL` (`OQ-B2B-01`) | `DENY` (Metadata only) | `DENY` (Abuse review only) |
| Create / update / reorder / delete profile entities | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `DENY` |
| Execute reviewed resume/profile import (`OQ-PROF-02`) | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `DENY` |
| **AI Assistance (`ADR-005`)** | | | | | | | | |
| Request AI suggestion (`AISuggestion`) | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `DENY` |
| `Approve` / `Edit + Approve` / `Reject` AI suggestion | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW (Audited)` | `DENY` | `DENY` | `DENY` | `DENY` |
| View workspace `AIUsage` quota consumption | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `CONDITIONAL` (Org Pool) | `ALLOW (Audited)` | `ALLOW (Audited)` |
| **Portfolio & Templates (`ADR-004`)** | | | | | | | | |
| Browse active `Templates` catalog | `ALLOW` (Marketing) | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` |
| Create / edit draft `Portfolio` & switch template | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `DENY` |
| Preview unpublished `Portfolio` draft | `DENY` | `CONDITIONAL` | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` | `DENY` | `DENY` | `DENY` |
| Leave review comments / readiness feedback | `DENY` | `CONDITIONAL` | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` | `CONDITIONAL` | `DENY` | `DENY` |
| Publish / republish / rollback / unpublish `Portfolio` | `DENY` | `DENY` | `DENY` (Owner gate) | `ALLOW (Audited)` | `DENY` | `CONDITIONAL` (Org gate `OQ-B2B-02`) | `DENY` | `DENY` (Takedown only) |
| Read active public `PublishedVersion` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` |
| **Domains & Routing (`ADR-006`)** | | | | | | | | |
| Claim / change path slug or platform subdomain | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` | `DENY` | `CONDITIONAL` (`OQ-B2B-03`) | `DENY` | `DENY` |
| Register / verify / remove custom domain | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` | `DENY` | `CONDITIONAL` (`OQ-B2B-03`) | `DENY` | `ALLOW (Audited)` (Revoke) |
| Inspect DNS verification & TLS diagnostics | `DENY` | `DENY` | `DENY` | `ALLOW` | `DENY` | `CONDITIONAL` (Org Domain) | `ALLOW (Audited)` | `ALLOW (Audited)` |
| **Resume Studio (`ADR-004`)** | | | | | | | | |
| Create / edit `Resume` & save `ResumeVersion` | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `DENY` |
| View / download `Resume` export artifact | `DENY` (Unless `OQ-PUB-05`) | `CONDITIONAL` | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` | `DENY` | `DENY` | `DENY` |
| **Media Assets** | | | | | | | | |
| Upload / delete workspace `MediaAsset` | `DENY` | `DENY` | `CONDITIONAL` | `ALLOW` | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` (Abuse) |
| Fetch draft / private `MediaAsset` | `DENY` | `CONDITIONAL` | `CONDITIONAL` | `ALLOW` | `CONDITIONAL` | `DENY` | `DENY` | `ALLOW (Audited)` (Abuse) |
| Fetch media referenced by active `PublishedVersion` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` | `ALLOW` |
| **B2B Organization & Billing** | | | | | | | | |
| Manage org cohorts, bulk invites, org branding | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` | `ALLOW (Audited)` (Read) | `ALLOW (Audited)` |
| Manage workspace / org subscription & billing (`OQ-BILL-*`) | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` (Personal) | `DENY` | `ALLOW (Audited)` (Org) | `ALLOW (Audited)` (Read) | `ALLOW (Audited)` |
| **Platform Administration & Audit** | | | | | | | | |
| Publish / deprecate global `Templates` & reserved slugs | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` |
| Emergency abuse takedown / suspend public URL | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `ALLOW (Audited)` |
| Read workspace-scoped security activity log | `DENY` | `DENY` | `DENY` | `ALLOW` | `DENY` | `ALLOW` (Org scope) | `ALLOW (Audited)` | `ALLOW (Audited)` |
| Mutate or delete `AuditLog` entries | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` | `DENY` (Immutable) |

---

## 4. Cross-Workspace, B2B Ownership, and Privilege Isolation Rules

### 4.1 Cross-Workspace Tenant Isolation (`Confirmed` via `ADR-003`)
1. **Compound Scoped Queries:** Every data-access query on workspace child resources (`Experience`, `Project`, `PortfolioSection`, `ResumeVersion`, `AISuggestion`, `MediaAsset`) must constrain both the entity primary key **and** the verified `workspaceId` (for example `WHERE id = :entityId AND workspace_id = :verifiedWorkspaceId`).
2. **Cross-Entity Reference Integrity:** A `Portfolio` or `Resume` in `Workspace A` must never be permitted to link a `ProfessionalProfile` item, `MediaAsset`, or `DomainMapping` owned by `Workspace B`. Server validation rejects cross-workspace foreign references on write.

### 4.2 B2B Organization vs Individual Career Ownership Boundary (`Proposed` Baseline, Gated on `OQ-B2B-01`)
1. **No Silent Employer/College Editing of Personal Truth:** Even when an individual is sponsored by an `Organization`, `ORG_ADMIN` cannot arbitrarily alter the individual's personal `Experiences`, `Educations`, or `Skills` without user initiation, preserving career authenticity.
2. **Scoped Institutional Controls:** An `Organization` controls its own seats, institutional templates/logos, institutional subdomains (`OQ-B2B-03`), and cohort readiness reporting (`OQ-B2B-02`).
3. **Clean Offboarding / Graduation:** Revoking `ORG_MEMBER` status removes access to institutional seats and institutional subdomains without deleting the user's underlying `User` identity or personal career profile (final legal/tenancy mechanics tracked in `OQ-B2B-01`).

### 4.3 Support & Platform Admin Guardrails (`Confirmed` via `ADR-003`)
1. **No Password / Token Visibility:** Neither `SUPPORT_ADMIN` nor `PLATFORM_ADMIN` can ever view password hashes, session tokens, OAuth refresh tokens, or DNS secret signing keys.
2. **Explicit Elevation & Ticket Context:** Accessing `SUPPORT_ADMIN` or `PLATFORM_ADMIN` endpoints requires dedicated role verification, short-lived step-up session freshness, and mandatory reason/ticket metadata logged to `AuditLog`.

---

## 5. Mandatory Authorization Negative Test Requirements (Phase 8-10 Gate)

Per `AGENTS.md` Section 6 (Definition of Done), implementation PRs in Phases 8-10 must include automated negative integration tests proving:

1. **Unauthenticated Rejection:** Every non-public endpoint rejects unauthenticated requests (`401`).
2. **Horizontal Cross-Workspace Isolation (IDOR):** Authenticated `User A` (`WS_OWNER` of `Workspace A`) attempting to read, update, delete, publish, export, upload media into, verify domains on, or approve AI suggestions in `Workspace B` is deterministically rejected (`403`/`404`) with zero database mutation.
3. **Cross-Workspace Foreign-Key Injection Prevention:** Attempting to attach `Workspace B`'s `MediaAsset` or `Experience` ID into `Workspace A`'s `Portfolio` or `Resume` fails validation server-side.
4. **Role Escalation Prevention:** A lower-privileged workspace collaborator/reviewer (`WS_REVIEWER` / `WS_EDITOR`) or `SUPPORT_ADMIN` attempting `WS_OWNER` or `PLATFORM_ADMIN` mutations is rejected.
5. **Draft & Unpublished Isolation:** `PUBLIC_VISITOR` requesting an unpublished slug, a draft preview route, a pending-verification custom domain, or a draft-only `MediaAsset` receives zero private career data.
