# Phase 2: Non-Functional Requirements, Scope Phasing, and Traceability Matrix

**Document ID:** `DOC-P2-05`  
**Phase:** Phase 2 - Product Discovery & Detailed Requirements  
**Status:** `Proposed` (Submitted for Phase 2 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-Product-Requirements-Document.md`](01-Product-Requirements-Document.md), [`02-Personas-and-User-Journeys.md`](02-Personas-and-User-Journeys.md), [`03-Roles-and-Permissions-Matrix.md`](03-Roles-and-Permissions-Matrix.md), [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md)

---

## 1. Non-Functional Requirements Catalog (`NFR-*`)

Qualitative security and architectural invariants derived from `ADR-001`..`ADR-006` are `Confirmed`. Quantitative latency, uptime, and RTO/RPO numeric thresholds are `Proposed` engineering targets subject to Phase 3 architecture sizing and `OQ-OPS-04` confirmation.

### 1.1 Security, Tenant Isolation & Domain Safety (`NFR-SEC-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard |
|---|---|---|---|
| `NFR-SEC-01` | **100% Server-Side Tenant Isolation (`ADR-003`):** Zero cross-workspace reads, mutations, media leaks, export leaks, or foreign-key injections across all HTTP endpoints, background jobs, and AI pipelines. | `Confirmed` | 100% pass rate on automated negative cross-workspace authorization integration tests in CI (Phases 8-10). |
| `NFR-SEC-02` | **Encryption in Transit & at Rest:** Enforce TLS 1.2+ (`HTTPS` only, HSTS) across platform apps, subdomains, and verified custom domains; encrypt persistent databases, backups, and object storage at rest; hash passwords with modern memory-hard algorithms. | `Confirmed` | Zero plaintext HTTP serving of authenticated sessions or published portfolios; verified in Phase 12 security checklist. |
| `NFR-SEC-03` | **Custom Domain Anti-Hijacking & Subdomain Takeover Defense (`ADR-006`):** Never route traffic or issue TLS certificates for unverified domains; enforce workspace-unique DNS TXT/CNAME challenges; block reserved system slugs/subdomains; purge domain mappings upon removal. | `Confirmed` | Automated domain-claim collision and dangling-domain tests pass in Phase 10. |
| `NFR-SEC-04` | **Media & Rich-Text XSS Prevention:** Validate uploaded file MIME types and magic bytes against strict server allowlists; enforce size caps; serve user media from safe delivery origins/headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`); sanitize rich text server-side. | `Confirmed` | Stored-XSS and malicious file-upload test payloads deterministically blocked in Phase 10. |
| `NFR-SEC-05` | **Secret & Log Redaction Hygiene:** Store all credentials, signing keys, database URLs, and AI provider keys exclusively in environment/secret stores; automatically redact tokens, passwords, and sensitive PII from logs and error envelopes. | `Confirmed` | Static secret scanning + structured error-envelope verification in CI. |

### 1.2 Privacy, Data Minimization & Lifecycle Compliance (`NFR-PRIV-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard |
|---|---|---|---|
| `NFR-PRIV-01` | **AI Data Minimization & User Control (`ADR-005`):** Transmit only minimal workspace-authorized fields required for an explicit user-triggered AI action; never train external public models on private tenant records without explicit opt-in; never overwrite user data without `Approve` / `Edit + Approve`. | `Confirmed` | Verified by `AI` adapter unit/integration tests and payload inspection assertions. |
| `NFR-PRIV-02` | **Data Portability Export:** Enable `Workspace Owners` to export their canonical `ProfessionalProfile`, `Portfolio` configurations, and `Resume` configurations in a clean machine-readable archive (`JSON` + exported documents). | `Proposed` (`OQ-OPS-01`) | Self-serve workspace export completes asynchronously or inline with full workspace ownership verification. |
| `NFR-PRIV-03` | **Right-to-Erasure & Takedown Cascade:** Deleting an account or workspace immediately unpublishes public URLs (`< 5 minutes` cache invalidation target `Proposed`) and executes governed purge cascades across primary tables, `MediaAssets`, `AISuggestions`, and backups per retention SLA (`OQ-OPS-02`). | `Proposed` (`OQ-OPS-01`, `OQ-OPS-02`) | Post-deletion probes to former public URLs return `404` and workspace records become inaccessible immediately. |

### 1.3 Performance & Scalability (`NFR-PERF-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard (`Proposed`) |
|---|---|---|---|
| `NFR-PERF-01` | **Public Portfolio Rendering Speed:** Serve immutable `PublishedVersion` snapshots via read-optimized caching across path (`platform.com/username`), subdomain (`username.platform.com`), and custom domain (`www.username.com`) routes. | `Proposed` | Public portfolio HTML `p95` TTFB `< 300 ms` on cached reads; Core Web Vitals targets: `LCP < 2.5 s`, `CLS < 0.1`, `INP < 200 ms` on standard mobile/desktop profiles. |
| `NFR-PERF-02` | **Authoring Studio Responsiveness:** Keep authenticated CRUD operations across `ProfessionalProfile`, `Portfolio` draft configuration, and `Resume` selection fast within the modular monolith. | `Proposed` | Standard read/write API `p95` latency `< 400 ms` (excluding external AI inference and document rendering). |
| `NFR-PERF-03` | **Bounded AI & Document Export Execution:** Enforce explicit upstream timeouts, retries, and graceful degradation on external AI provider calls and resume PDF/DOCX exports. | `Confirmed` principle / `Proposed` bounds | Single-section AI suggestion `p95 < 8 s` (hard timeout `<= 25 s` with clean fallback error); single-resume PDF export `p95 < 5 s`. |

### 1.4 Reliability, Availability & Operational Resilience (`NFR-REL-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard (`Proposed` Pending `OQ-OPS-04`) |
|---|---|---|---|
| `NFR-REL-01` | **Decoupled Public Serving Resilience:** Public portfolio serving from `PublishedVersion` snapshots must remain operational even if external AI providers or background export workers experience an outage. | `Confirmed` (`ADR-005`, `ADR-006`) | Simulated AI provider failure causes zero degradation on public portfolio routes or manual profile editing. |
| `NFR-REL-02` | **Service Availability Targets (SLOs):** Maintain high availability for public portfolio resolution and authoring workflows. | `Proposed` (`OQ-OPS-04`) | `99.9%` monthly uptime target for public portfolio serving; `99.5%` monthly uptime target for authenticated authoring studio (subject to `OQ-OPS-04` infra budget confirmation). |
| `NFR-REL-03` | **Backup, Recovery & Job Idempotency:** Automate encrypted point-in-time database backups, durable media storage replication, and idempotent retries for DNS verification, export generation, and webhook processing. | `Proposed` (`OQ-OPS-04`) | Proposed `RPO <= 1 hour` and `RTO <= 4 hours` (to be confirmed in `OQ-OPS-04` and tested via restore drills in Phase 12/13). |

### 1.5 SEO, Accessibility & Internationalization Readiness (`NFR-SEO-*`, `NFR-A11Y-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard |
|---|---|---|---|
| `NFR-SEO-01` | **Public Portfolio SEO & Canonical Hygiene:** Render semantic HTML headings, clean metadata (`title`, `description`, OpenGraph, Twitter/X cards, structured `Person` JSON-LD when `index` is enabled), canonical link tags across multi-mode URLs, and instant `noindex` enforcement when opted out. | `Proposed` (`OQ-PROD-03`) | Automated HTML/metadata validation across all starter templates. |
| `NFR-A11Y-01` | **Accessibility Compliance (WCAG 2.1 AA):** Ensure both the authoring workspace UI (including AI suggestion diff review) and all first-party public portfolio templates support full keyboard navigation, screen-reader semantics, focus management, and AA color contrast. | `Proposed` | Zero critical/serious axe/WCAG 2.1 AA violations in Phase 6/10 audits. |
| `NFR-A11Y-02` | **Responsive & Locale-Safe Rendering:** Render cleanly across mobile (`320px+`), tablet, and desktop viewports (`Confirmed`), and handle UTF-8 international names, flexible phone/location formats, and configurable date display (`OQ-PROD-04`). | `Confirmed` / `Proposed` (`OQ-PROD-04`) | Verified across responsive viewport matrix in Phase 6/10. |

### 1.6 Observability, Auditing & Modularity (`NFR-OBS-*`)

| ID | Requirement | Epistemic Status | Target / Verification Standard |
|---|---|---|---|
| `NFR-OBS-01` | **Structured Telemetry & Cost Metering:** Propagate request correlation IDs across HTTP requests and background jobs; track latency/error rates per module, custom-domain verification health, and granular `AIUsage` token/cost metrics per workspace. | `Confirmed` (`ADR-005`) | Dashboards and alert rules verified prior to Phase 12 launch (`OQ-TECH-06`). |
| `NFR-OBS-02` | **Modular Monolith Boundary Integrity (`ADR-001`):** Enforce strict module dependency rules across all 16 internal modules so cross-module interactions occur exclusively via public module contracts. | `Confirmed` (`ADR-001`) | Architectural boundary lint rules enforced in CI from Phase 8 onward. |

---

## 2. Release Scope Phasing Matrix (`Proposed` Baseline Pending `OQ-PROD-02`)

To balance fast, high-quality B2C launch execution against full B2B and custom-domain extensibility, capabilities are phased across three horizons without compromising `ADR-001`..`ADR-006` architectural foundations:

| Capability Area | `MVP` (Initial Launch Target - `Proposed`) | `Phase-Next` (Fast-Follow Release - `Proposed`) | `Conditional on Open Question` / `Future` |
|---|---|---|---|
| **Identity & Workspace** | Self-serve registration/login, email verification, session revocation, automatic personal `Workspace` provisioning, workspace data export & deletion (`FR-IDN-01,03,04`, `FR-WS-01,03`). | Multi-workspace switcher UX for users spanning personal + org contexts (`FR-WS-02`). | Additional OAuth/SSO providers (`OQ-WS-01`); multiple personal workspaces (`OQ-WS-02`); personal workspace collaborators/coaches (`OQ-WS-04`). |
| **Canonical `ProfessionalProfile`** | Complete structured CRUD across all cross-industry career sections (`Experience`, `Education`, `Skill`, `Project`, `Certification`, `Achievement`, `SocialLink`), completeness guidance, presentation override model (`FR-PROF-01..03,05`). | Richer vertical section presets and guided career-transition templates. | Reviewed PDF/DOCX resume import onboarding (`OQ-PROF-02`). |
| **Templates & `Portfolio` CMS** | Curated starter `Templates` across core personas (`OQ-TPL-01`), schema-driven theme tokens, section/item selection & ordering, lossless template switching, responsive draft preview, SEO/`noindex` controls (`FR-CMS-01..03`, `FR-TPL-01..03`, `FR-PORT-01..04`). | Expanded persona template library and advanced visual theme presets (`OQ-TPL-03`). | Multiple concurrent live portfolios per workspace (`OQ-PUB-01`); unlisted/passphrase portfolio links (`OQ-PUB-05`). |
| **Multi-Mode `Publishing`** | Immutable `PublishedVersion` snapshots, `Republish`/`Rollback`/`Unpublish`, Mode A (`platform.com/username`), Mode B (`username.platform.com`), and architectural/domain model readiness + DNS challenge engine for Mode C (`www.username.com`) (`FR-PUB-01..04`). | Automated apex + `www` custom-domain self-serve onboarding wizard if sequenced after initial B2C validation (`OQ-PROD-02`). | Public directory/search opt-in (`OQ-PROD-03`); B2B institutional subdomains (`OQ-B2B-03`). |
| **`Resume` Studio** | Multiple role-targeted `Resumes` per profile, ATS-clean starter layouts (`OQ-RES-02`), item/bullet curation, immutable `ResumeVersion` history, deterministic PDF export (`FR-RES-01..04`). | Additional export formats (such as editable DOCX or hosted web resume view per `OQ-RES-01`). | AI job-description tailoring & gap analysis (`OQ-RES-04`). |
| **Day-One `AI` Assistance** | Provider-agnostic `AI` service, grounded improvements for Headline, Summary, Experience bullets, and Project descriptions, mandatory `Reject / Edit / Approve` diff UI, anti-fabrication validators, `AIUsage` metering (`FR-AI-01..03,05`). | Deeper tone/persona coaching presets and batch section review workflows. | AI JD role tailoring (`OQ-RES-04`); commercial credit top-ups (`OQ-AI-03`, `OQ-BILL-01`). |
| **B2B `Organization` Module** | Clean `Organization` & `Workspace` schema/auth separation (`FR-ORG-01`, `ADR-003`) ensuring zero rework later. | Full `Organization Admin` portal: bulk cohort CSV/SSO onboarding, cohort readiness analytics, coach review workflows, alumni portability (`FR-ORG-02..04`). | Institutional custom domain enforcement (`OQ-B2B-03`); enterprise HRIS/LMS integrations (`Future`). |
| **`Billing`, `Analytics`, `Admin` & `Audit`** | Declarative entitlement policy seam (`FR-BILL-01`), template/reservation admin, emergency abuse takedown, read-scoped audited support console, immutable `AuditLog` (`FR-ADM-01..03`, `FR-AUD-01`). | Privacy-safe portfolio view analytics (`FR-ANL-01`); live B2C/B2B subscription checkout once `OQ-BILL-01..03` are confirmed (`FR-BILL-02`). | Multi-currency enterprise PO/invoicing automation (`OQ-BILL-02..03`). |

---

## 3. Open Questions Impact Analysis and Phase Gate Decision Guide

In strict compliance with `AGENTS.md` (Zero Silent Assumptions Rule), **no `Open` question in `03-Open-Questions-Register.md` has been silently closed**. The table below documents how Phase 2 isolates each `Open` question behind an explicit seam and identifies which items require Engineering Lead resolution at the **Phase 2 Gate** vs **Phase 3 / Phase 4 Gates**.

| OQ Category & IDs | Decision Needed | How Phase 2 Preserves Clean Seams Today | Recommended Default for Engineering Lead Review (`Proposed`) | Blocking Gate |
|---|---|---|---|---|
| `OQ-PROD-01` | Final brand name & primary domain | Parameterized `{platform-domain}` across all specs and URL rules (`FR-PUB-02..03`). | Confirm canonical brand/domain before Phase 3/12 DNS & email setup. | Phase 3 / 12 |
| `OQ-PROD-02` | Exact MVP vs fast-follow boundary (e.g. Mode C custom domain UI & B2B portal timing) | Mode C and B2B schemas/contracts included in `FR-PUB-04` and `FR-ORG-01`; rollout gated cleanly in Section 2 above. | Ship B2C full loop (`Profile + Portfolio Mode A/B/C + Resume PDF + Grounded AI`) first; sequence B2B cohort portal as `Phase-Next`. | **Phase 2 Gate** |
| `OQ-PROD-03` | Public directory search vs direct-link + opt-in SEO | `FR-PORT-04` models per-portfolio `index`/`noindex` toggle without assuming a public directory. | Direct-link + user-controlled search-engine `index`/`noindex` (`default: index` on publish); defer platform-wide directory search to `Future`. | **Phase 2 Gate** |
| `OQ-PROD-04` | Launch locales & formatting rules | `ProfessionalProfile` (`DOC-P2-04`) uses UTF-8 strings, ISO `YYYY-MM` dates, and flexible location/phone fields. | English (`en`) UI at MVP launch with UTF-8 international name/location support and configurable date rendering (`MMM YYYY`). | **Phase 2 Gate** |
| `OQ-WS-01` | MVP authentication methods | `FR-IDN-01..02` decouples `User` from auth provider links. | Email + verified password (or magic link) + Google OAuth in MVP; GitHub/LinkedIn/SSO extensible via `Identity` adapter. | Phase 2 / 3 Gate |
| `OQ-WS-02`, `OQ-WS-03` | User-to-Workspace (`1:1` vs `1:N` personal) and Workspace-to-Profile (`1:1` vs `1:N`) cardinality | `FR-WS-01..02` and `FR-PROF-01` scope everything to `workspaceId`. | 1 default personal `Workspace` per B2C user (plus `0..N` B2B org affiliations) and `1:1` `Workspace -> ProfessionalProfile` for clean ownership clarity. | **Phase 2 / 4 Gate** |
| `OQ-WS-04` | Collaborator / mentor roles in personal workspaces | `DOC-P2-03` defines `WS_EDITOR` and `WS_REVIEWER` cleanly as `CONDITIONAL`. | Keep MVP personal workspaces single-owner (`WS_OWNER`); enable `WS_REVIEWER` alongside coach/B2B review flows in `Phase-Next`. | **Phase 2 Gate** |
| `OQ-TPL-01`, `OQ-TPL-03` | Starter template count/categories & customization depth | `FR-TPL-01..02` defines persona categories and schema-driven theme tokens. | Ship 4-6 responsive starter templates covering Student/Fresher, Developer, Designer, Professional/Consultant, and Minimal General with curated color/font presets. | Phase 2 / 6 Gate |
| `OQ-TPL-02`, `OQ-TPL-04` | Internal template packaging & minor/major version pinning | `FR-TPL-03` pins `templateVersion` per `PublishedVersion`. | First-party schema + component renderers (zero untrusted HTML/JS); pin major versions on `PublishedVersion` while allowing safe patch security fixes. | Phase 3 / 4 Gate |
| `OQ-PROF-01..03` | Canonical profile fields, PDF/DOCX import, and override sync UX | `DOC-P2-04` Section 2 & Section 1.2 define full proposed taxonomy and non-destructive override precedence. | Approve `DOC-P2-04` field taxonomy; keep presentation overrides local by default with explicit "Promote to Profile" action; include reviewed resume import as `MVP` or fast-follow accelerator. | **Phase 2 Gate** |
| `OQ-PROF-04` | Structured AST/Markdown vs sanitized HTML storage | `FR-CMS-02` enforces server-side sanitization and cross-output rendering compatibility. | Store constrained structured JSON AST or strict CommonMark subset so both web templates and PDF/DOCX resume renderers consume clean structured nodes. | Phase 3 / 4 Gate |
| `OQ-RES-01..04` | Resume export formats, layout count, version snapshot immutability, AI JD tailoring | `FR-RES-01..04` & `FR-AI-04` separate layout, immutable `ResumeVersions`, and grounded tailoring. | ATS-clean PDF + 2-3 clean layouts + immutable `ResumeVersion` snapshots in `MVP`; DOCX export and AI JD tailoring in `MVP` fast-follow / `Phase-Next`. | **Phase 2 Gate** |
| `OQ-AI-01..04` | AI vendor/models, MVP AI surfaces, workspace quotas, suggestion retention TTL | `DOC-P2-04` Section 5 defines vendor-neutral capabilities, state machine, anti-fabrication rules, and `AIUsage` hooks. | Confirm 4 core MVP AI capabilities (`Headline`, `Summary`, `Experience Bullets`, `Project Polish`); select concrete provider (`OQ-AI-01`) and quota caps (`OQ-AI-03`) in Phase 3. | Phase 2 / 3 Gate |
| `OQ-PUB-01..05` | Concurrent portfolios, slug rules, snapshot pinning on profile edit, custom-domain TLS stack, unlisted links | `FR-PUB-01..05` & `DOC-P2-04` Section 3.3 define snapshot isolation and URL reservation rules. | Pin live portfolios to explicit `PublishedVersion` until `Republish` (`OQ-PUB-03`); unify Mode A & B `slug` per portfolio (`OQ-PUB-02`); resolve TLS infra (`OQ-PUB-04`) in Phase 3. | **Phase 2 / 3 Gate** |
| `OQ-B2B-01..04` | Post-graduation profile ownership, org admin capabilities, org domains, B2B launch timing | `FR-ORG-01..04` & `DOC-P2-03` preserve personal career ownership while scoping org governance. | Confirm personal lifelong ownership of `ProfessionalProfile` (`OQ-B2B-01`) so Phase 4 foreign keys model personal ownership + org sponsorship cleanly from day one. | **Phase 2 / 4 Gate** |
| `OQ-BILL-01..03` | B2C/B2B plan tiers, pricing model, payment gateways | `FR-BILL-01` isolates all limits behind declarative `EntitlementService` checks with zero hardcoded paywalls. | Keep configurable entitlement limits without payment blocking during initial build until commercial packaging & gateway (`OQ-BILL-01..03`) are approved. | Phase 2 / 3 Gate |
| `OQ-TECH-01..06` | App stack, DB engine, queue/cache, cloud/CDN, email, observability | Zero stack assumptions made anywhere in Phase 2 docs. | Evaluate and lock via ADRs in **Phase 3 (System Architecture Design)**. | **Phase 3 Gate** |
| `OQ-OPS-01..04` | Privacy regimes (DPDP/GDPR), deletion SLAs, abuse moderation, RTO/RPO/SLOs | `NFR-PRIV-01..03`, `FR-ADM-02`, and `NFR-REL-01..03` establish privacy-by-design, takedown, and baseline targets. | Align privacy/erasure workflows with India DPDP Act + GDPR baseline principles (`OQ-OPS-01`); finalize infra RTO/RPO (`OQ-OPS-04`) in Phase 3/12. | Phase 2 / 3 Gate |

---

## 4. End-to-End Requirements Traceability Matrix (`RTM`)

This matrix traces every strategic **Business Objective (`BO-*`)** through **Personas (`P-*`)**, **User Journeys (`UJ-*`)**, **Functional & Non-Functional Requirements (`FR-*`, `NFR-*`)**, **Architecture Decisions (`ADR-*`)**, **Open Questions (`OQ-*`)**, and **Downstream Verification Gates**.

| Business Objective | Target Personas | User Journeys | Governing `FR-*` Requirements | Governing `NFR-*` Requirements | ADRs | Linked `OQ-*` | Downstream Design & QA Gates |
|---|---|---|---|---|---|---|---|
| **`BO-01`:** Single reusable `ProfessionalProfile` across career stages | `P-B2C-01..08` | `UJ-01`, `UJ-02`, `UJ-04`, `UJ-06`, `UJ-07` | `FR-WS-01`, `FR-PROF-01..05`, `FR-PORT-01..03`, `FR-RES-01` | `NFR-OBS-02`, `NFR-PRIV-02`, `NFR-A11Y-02` | `ADR-001`, `ADR-003`, `ADR-004` | `OQ-WS-02..03`, `OQ-PROF-01..04` | Phase 4 ERD, Phase 5 Profile APIs, Phase 9/10 Template-Switch & Override Tests |
| **`BO-02`:** Rapid onboarding-to-first-publish for students, freshers & professionals | `P-B2C-01..05`, `P-EXT-01` | `UJ-01`, `UJ-02`, `UJ-04`, `UJ-05` | `FR-IDN-01..02`, `FR-WS-01`, `FR-PROF-02..04`, `FR-CMS-01..03`, `FR-TPL-01..02`, `FR-PUB-01..03` | `NFR-PERF-01..02`, `NFR-A11Y-01..02`, `NFR-SEO-01` | `ADR-002`, `ADR-004`, `ADR-006` | `OQ-PROD-01..04`, `OQ-WS-01`, `OQ-TPL-01`, `OQ-PROF-02` | Phase 6 Onboarding/Editor UX, Phase 10 E2E Publish Tests, Phase 11 Cohort UAT |
| **`BO-03`:** Trustworthy day-one AI assistance with zero silent overwrites or fabrication | `P-B2C-01..08` | `UJ-03`, `UJ-06` | `FR-AI-01..05`, `FR-AUD-01` | `NFR-PRIV-01`, `NFR-PERF-03`, `NFR-REL-01`, `NFR-OBS-01` | `ADR-005` | `OQ-AI-01..04`, `OQ-RES-04` | Phase 3 AI Adapter Spec, Phase 6 Diff Review UX, **Phase 10 Mandatory AI State & Anti-Fabrication Tests** |
| **`BO-04`:** Multi-mode portfolio publishing (Path URL, Subdomain, Custom Domain) | `P-B2C-01..08`, `P-OPS-01`, `P-EXT-01` | `UJ-05`, `UJ-07`, `UJ-10` | `FR-PORT-04`, `FR-PUB-01..05`, `FR-MED-02`, `FR-ADM-01..02` | `NFR-SEC-02..03`, `NFR-PERF-01`, `NFR-REL-01..02`, `NFR-SEO-01` | `ADR-006` | `OQ-PROD-01..03`, `OQ-PUB-01..05`, `OQ-OPS-03` | Phase 3 Routing/TLS Design, Phase 5 Domain APIs, **Phase 10 Snapshot Isolation & Domain Takeover Tests** |
| **`BO-05`:** Role-specific curated `Resumes` & immutable version history | `P-B2C-01..07`, `P-EXT-01` | `UJ-06`, `UJ-07`, `UJ-09` | `FR-RES-01..04`, `FR-PROF-05`, `FR-AI-04` | `NFR-PERF-03`, `NFR-SEC-01`, `NFR-A11Y-02` | `ADR-004`, `ADR-005` | `OQ-RES-01..04`, `OQ-PROF-03..04` | Phase 3 Export Engine Selection, Phase 4 `ResumeVersions` Schema, Phase 10 Export & Snapshot Tests |
| **`BO-06`:** Dual B2C + B2B institutional readiness without schema rework | `P-B2B-01..03`, `P-B2C-01..02` | `UJ-08`, `UJ-09` | `FR-AUTHZ-01..03`, `FR-WS-02`, `FR-ORG-01..04`, `FR-BILL-01..02` | `NFR-SEC-01`, `NFR-PRIV-02..03`, `NFR-OBS-02` | `ADR-001`, `ADR-003` | `OQ-WS-02..04`, `OQ-B2B-01..04`, `OQ-BILL-01..02` | Phase 4 Org/Workspace ERD, Phase 5 AuthZ Scopes, Phase 10 Multi-Org Isolation Tests |
| **`BO-07`:** Enterprise-grade tenant isolation, RBAC, media safety & privacy compliance | `P-OPS-01`, All Tenant Personas | `UJ-01..10` | `FR-IDN-03..04`, `FR-AUTHZ-01..03`, `FR-WS-03`, `FR-MED-01..02`, `FR-ADM-02..03`, `FR-AUD-01` | `NFR-SEC-01..05`, `NFR-PRIV-01..03`, `NFR-OBS-01` | `ADR-003`, `ADR-006` | `OQ-OPS-01..03` | Phase 3 Security Spec, Phase 4 FK Constraints, **Phase 10 Mandatory Negative Isolation & XSS/Media Tests** |
| **`BO-08`:** Sustainable unit economics & modular monolith operational simplicity | `P-OPS-01`, Engineering Team | `UJ-03`, `UJ-10` | `FR-AI-01`, `FR-AI-05`, `FR-BILL-01`, `FR-ANL-01` | `NFR-PERF-01..03`, `NFR-REL-02..03`, `NFR-OBS-01..02` | `ADR-001`, `ADR-002`, `ADR-005` | `OQ-AI-01`, `OQ-AI-03`, `OQ-BILL-01..03`, `OQ-TECH-01..06`, `OQ-OPS-04` | Phase 3 Stack Selection ADRs, Phase 8 CI Boundary Linting, Phase 13 Cost/SLO Operations |
