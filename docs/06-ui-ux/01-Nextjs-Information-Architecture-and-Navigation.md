# Phase 6: Next.js Information Architecture and Navigation

**Document ID:** `DOC-P6-01`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-003`, `ADR-006`, `ADR-007`; Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`01-API-Architecture-and-OpenAPI-Standards.md`](../05-api-design/01-API-Architecture-and-OpenAPI-Standards.md), [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md), [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md)

---

## 1. Purpose and Frontend Boundary

This document specifies the `Next.js` (TypeScript, App Router) information architecture that Phase 8 will scaffold under `src/frontend/`. Phase 6 defines routes, shells, and navigation only. It does not add application files.

`Confirmed` constraints the shell must keep:

1. **Typed API only (`ADR-007`):** Server Components, Route Handlers, and client mutations call `FastAPI` through the generated OpenAPI client in `src/frontend/src/lib/api-client/`. The web tier has zero PostgreSQL, Redis, AI SDK, and payment-secret access.
2. **Cookie scope (`DOC-P5-01` Sec. 4.1):** `__Host-pb_session` is host-only on `app.{platform-domain}`. Public portfolio hosts never receive that cookie, and the public SDK strips `Cookie` and `Authorization` before `GET /api/v1/public/portfolios/resolve`.
3. **Workspace is the security boundary (`ADR-003`):** Studio URLs include `workspaceId`. The server still authorizes every call. A missing membership renders `SCR-STU-404` from `404 WORKSPACE_NOT_FOUND` and shows no foreign workspace data.
4. **Brand domain stays parameterized (`OQ-PROD-01`):** Every host below uses `{platform-domain}`. The UI does not lock a production domain.

---

## 2. Host Classification (`proxy.ts` Contract)

`src/frontend/src/proxy.ts` (`DOC-P3-02` Sec. 5) classifies the request host before any App Router layout runs.

| Host class | Example | App Router owner | Session cookie | FastAPI client |
|---|---|---|---|---|
| `APP` | `https://app.{platform-domain}` | `(marketing)`, `(auth)`, `(studio)`, `(org)`, `(admin)` | Forward `__Host-pb_session` on studio, org, and admin RSC fetches | Authenticated SDK |
| `PATH` | `https://{platform-domain}/{slug}` | Rewrite to `(public)/_sites/[siteKey]` | Strip | `PUBLIC_SDK`, `mode=PATH` |
| `SUBDOMAIN` | `https://{slug}.{platform-domain}` | Rewrite to `(public)/_sites/[siteKey]` | Strip | `PUBLIC_SDK`, `mode=SUBDOMAIN` |
| `CUSTOM` | `https://www.customer.example` | Rewrite to `(public)/_sites/[siteKey]` | Strip | `PUBLIC_SDK`, `mode=CUSTOM_DOMAIN` |
| `APEX_REDIRECT` | `https://customer.example` when the row is `APEX_REDIRECT` | Pass through the API `308` | Strip | `PUBLIC_SDK` |

Reserved APP paths (`login`, `register`, `workspaces`, `admin`, `pricing`, and the rest of the `DOC-P2-04` Sec. 3.3 blocklist) are never treated as Mode A slugs. `{platform-domain}` itself does not serve the studio.

`siteKey` is an opaque rewrite key derived from mode plus normalized host plus path. It is not a workspace id and is not trusted for authorization. The resolver response is the only content source (`DOC-P5-04` Sec. 1).

```mermaid
flowchart TD
    req[Incoming request] --> proxy[proxy.ts host class]
    proxy --> appHost[APP host]
    proxy --> publicHost[PATH SUBDOMAIN or CUSTOM]
    appHost --> session{Session cookie present}
    session -->|No and route is studio org or admin| login[Redirect to login with return path]
    session -->|Yes or route is marketing or auth| appTree[App Router groups]
    publicHost --> strip[Strip Cookie and Authorization]
    strip --> resolve["GET /api/v1/public/portfolios/resolve"]
    resolve --> html[SSR or ISR snapshot HTML]
```

---

## 3. App Router Tree (`Proposed` for Phase 8)

Paths are relative to `src/frontend/src/app/`. Route groups do not appear in the URL. Dynamic segments use the API's identifiers (`workspace_id`, `portfolio_id`, `resume_id`, `organization_id`, `staging_id`, `domain_id`).

### 3.1 `(marketing)` on the APP host

| URL | Screen | Auth |
|---|---|---|
| `/` | `SCR-MKT-01` Landing | Public |
| `/pricing` | `SCR-MKT-02` Plan catalog | Public |
| `/templates` | `SCR-MKT-03` Template gallery | Public |
| `/templates/[templateSlug]` | `SCR-MKT-04` Template detail | Public |
| `/legal/terms`, `/legal/privacy` | `SCR-MKT-05` Legal | Public |
| `/abuse` | `SCR-MKT-06` Abuse report | Public |

Marketing template previews use catalog sample fixtures returned with the template schema. They do not call workspace profile APIs.

### 3.2 `(auth)` on the APP host

| URL | Screen | Primary endpoint |
|---|---|---|
| `/register` | `SCR-AUTH-01` | `POST /api/v1/auth/register` |
| `/login` | `SCR-AUTH-02` | `POST /api/v1/auth/login` |
| `/verify-email` | `SCR-AUTH-03` | `POST /api/v1/auth/email-verification/confirm` |
| `/password-reset` | `SCR-AUTH-04` | `POST /api/v1/auth/password-reset/request` |
| `/password-reset/confirm` | `SCR-AUTH-05` | `POST /api/v1/auth/password-reset/confirm` |
| `/oauth/[provider]/callback` | `SCR-AUTH-06` | `POST /api/v1/auth/oauth/{provider}/callback` |
| `/invitations/accept` | `SCR-AUTH-07` | `POST /api/v1/workspaces/invitations/accept` |
| `/organizations/invitations/accept` | `SCR-AUTH-08` | `POST /api/v1/organizations/invitations/accept` |

`SCR-AUTH-06` renders only for providers enabled at runtime (`OQ-WS-01`). Disabled providers return a safe "this sign-in method is unavailable" state and a link back to email login. The screen never embeds provider client secrets.

After `register` or `login`, the client stores `csrf_token` in memory for the tab and sends `X-CSRF-Token` on cookie-authenticated mutations (`DOC-P5-01` Sec. 4.1). The token is not written to `localStorage`.

### 3.3 `(studio)` on the APP host

| URL | Screen |
|---|---|
| `/workspaces` | `SCR-STU-01` Workspace list and switcher |
| `/onboarding` | `SCR-ONB-01`..`SCR-ONB-04` |
| `/workspaces/[workspaceId]` | Redirect to `dashboard` |
| `/workspaces/[workspaceId]/dashboard` | `SCR-STU-02` |
| `/workspaces/[workspaceId]/profile` | `SCR-PRF-01` section rail |
| `/workspaces/[workspaceId]/profile/imports/[stagingId]` | `SCR-IMP-02` |
| `/workspaces/[workspaceId]/portfolios` | `SCR-PRT-01` |
| `/workspaces/[workspaceId]/portfolios/new` | `SCR-PRT-02` |
| `/workspaces/[workspaceId]/portfolios/[portfolioId]` | `SCR-PRT-03` canvas |
| `/workspaces/[workspaceId]/portfolios/[portfolioId]/publish` | `SCR-PUB-01` |
| `/workspaces/[workspaceId]/portfolios/[portfolioId]/domains` | `SCR-PUB-02` and `SCR-PUB-03` |
| `/workspaces/[workspaceId]/portfolios/[portfolioId]/domains/[domainId]` | `SCR-PUB-03` wizard detail |
| `/workspaces/[workspaceId]/resumes` | `SCR-RES-01` |
| `/workspaces/[workspaceId]/resumes/[resumeId]` | `SCR-RES-02` |
| `/workspaces/[workspaceId]/media` | `SCR-STU-07` |
| `/workspaces/[workspaceId]/ai` | `SCR-AI-03` inbox |
| `/workspaces/[workspaceId]/members` | `SCR-STU-05` |
| `/workspaces/[workspaceId]/comments` | `SCR-STU-06` |
| `/workspaces/[workspaceId]/settings` | `SCR-STU-04` |
| `/workspaces/[workspaceId]/billing` | `SCR-BIL-01`..`SCR-BIL-04` |
| `/workspaces/[workspaceId]/audit` | `SCR-STU-08` |
| `/account` | `SCR-STU-03` and `SCR-STU-10` |

Profile section editors are panels inside `SCR-PRF-01`, addressable with `?section=` (`identity`, `experiences`, `educations`, `skills`, `projects`, `certifications`, `publications`, `achievements`, `services`, `testimonials`, `custom`, `social`) so a review comment can deep-link without a second routing tree.

### 3.4 `(org)` on the APP host

| URL | Screen |
|---|---|
| `/organizations` | `SCR-ORG-01` list |
| `/organizations/[organizationId]` | `SCR-ORG-01` home |
| `/organizations/[organizationId]/cohorts` | `SCR-ORG-02` |
| `/organizations/[organizationId]/cohorts/[cohortId]` | `SCR-ORG-02` detail and `SCR-ORG-04` |
| `/organizations/[organizationId]/members` | `SCR-ORG-03` |
| `/organizations/[organizationId]/billing` | `SCR-BIL-05` |
| `/organizations/[organizationId]/audit` | Org audit, same component contract as `SCR-STU-08` |

Org routes mount only when the caller has `org:read` or `org:manage`. While `OQ-B2B-04` is `Open`, the nav entry is hidden when the organization list is empty and the create action returns a policy denial. The routes stay in the tree so a later flag enables them without a new information architecture.

### 3.5 `(admin)` on the APP host

| URL | Screen | Guard |
|---|---|---|
| `/admin/moderation` | `SCR-ADM-01` | `platform:admin` plus step-up plus admin headers |
| `/admin/reserved-handles` | `SCR-ADM-02` | `platform:admin` or `platform:support_read` |
| `/admin/templates` | `SCR-ADM-03` | `platform:admin` |
| `/support/workspaces/[workspaceId]` | `SCR-ADM-04` | `platform:support_read`, read-only |

Admin screens collect `X-Admin-Ticket-Id` and `X-Admin-Reason-Code` in a persistent justification bar before the first admin fetch (`DOC-P5-01` Sec. 4.3). Support diagnostics render DNS, billing, and AI usage summaries and expose no mutation controls.

### 3.6 `(public)` portfolio renderer

| Internal route | Public URL | Screen |
|---|---|---|
| `/_sites/[siteKey]` | Mode A, B, or C | `SCR-SITE-01` when `resolution_outcome` is a snapshot; `SCR-SITE-02` on `404` |
| `/s/[token]` on the APP host | Unlisted share | `SCR-SITE-03` (`OQ-PUB-05`) |

`/s/[token]` stays on the APP host because `__Host-pb_shared_access` is path-scoped to the API and the share flow is authenticated by token, not by the studio session (`DOC-P5-01` Sec. 4.1). The public renderer does not mount studio providers, analytics cookies, or the AI client.

---

## 4. Studio Shell and Navigation by Role

`GET /api/v1/workspaces/{workspace_id}/my-permissions` drives the nav. The client hides links the permission set does not include. Hidden links are not a security control: direct URLs still receive `403` or `404` from `FastAPI` and render `SCR-STU-403`.

| Nav item | `WS_OWNER` | `WS_EDITOR` (`OQ-WS-04`) | `WS_REVIEWER` (`OQ-WS-04`) | `ORG_ADMIN` inside a member workspace |
|---|---|---|---|---|
| Dashboard | Show | Show | Show | No membership: `SCR-STU-404` |
| Profile | Write | Write | Read | No profile write |
| Portfolios | Write and publish | Write draft | Read preview | No publish |
| Resumes | Write | Write | Read | No resume write |
| Media | Write | Write | Read | Hidden |
| AI inbox | Generate and decide | Same when `ai:generate` and `ai:decide` are granted | Hidden | Hidden |
| Members | Manage | Hidden | Hidden | Hidden |
| Comments | Read and resolve | Read and write | Write comments | Hidden |
| Domains and billing | Manage | Hidden | Hidden | Hidden |
| Settings, export, deletion | Owner | Hidden | Hidden | Hidden |

`ORG_ADMIN` uses the `(org)` shell. That shell lists cohorts, invitations, readiness, org billing, and alumni detach. It does not embed a member's profile form. A placement row links to the member's published URL when one exists, and otherwise shows readiness status only (`FR-ORG-04`, `DOC-P2-03` Sec. 4.2).

### 4.1 Workspace Switcher (`OQ-WS-02` Remains `Open`)

`SCR-STU-01` lists every workspace returned by `GET /api/v1/workspaces`. The switcher in the studio header appears when that list contains more than one row (personal workspace plus any org-linked workspace). Creating an additional personal workspace calls `POST /api/v1/workspaces` and, on policy denial, shows the server `error_code` without offering a second local workspace. `OQ-WS-02` stays `Open`: the control follows the API policy.

Selecting a workspace navigates to `/workspaces/{workspaceId}/dashboard` and clears client caches for the previous workspace. In-memory CSRF stays with the session. Draft form state that is dirty prompts before the switch.

`OQ-WS-03` stays `Open`. The profile nav targets `GET /api/v1/workspaces/{workspace_id}/profile` (the primary profile). A profiles index appears only when `GET .../profiles` returns more than one row.

### 4.2 Dashboard (`SCR-STU-02`)

`GET .../dashboard` feeds four regions:

1. **Completeness:** score and the next missing profile sections (`FR-PROF-03`), linking into `?section=`.
2. **Presentations:** draft versus published state for each portfolio, and resume version counts.
3. **AI attention:** count of `PENDING_REVIEW` suggestions, linking to `SCR-AI-03`.
4. **Review:** open `cms_review_comments` when the caller can read them (`OQ-WS-04`, `OQ-B2B-02`).

The dashboard never shows another workspace's rows. Empty states invite the next authoring step (add experience, create a portfolio, create a resume) and do not auto-publish.

---

## 5. Global Chrome Behaviors

### 5.1 Session and Return Paths

Unauthenticated requests to `(studio)`, `(org)`, or `(admin)` redirect to `/login?return=`. The return path must be a same-origin path beginning with `/workspaces/`, `/organizations/`, `/admin/`, `/support/`, or `/onboarding`. External return URLs are dropped.

`GET /api/v1/auth/session` on studio layout load hydrates the user, memberships, and `csrf_token`. `401 AUTH_SESSION_REQUIRED` clears the in-memory CSRF value and redirects to login.

### 5.2 Step-Up Sheet (`SCR-ADM-05`)

When a mutation returns `403 AUTH_STEP_UP_REQUIRED`, a modal sheet asks for the password or the emailed step-up code (`POST /api/v1/auth/step-up/challenge` then `POST /api/v1/auth/step-up/verify`) and retries the original mutation once. The sheet is required for account deletion, password change, workspace export, workspace deletion, and every admin or support request (`DOC-P5-01` Sec. 4.3). The sheet does not reveal whether an email exists beyond the API's own response.

### 5.3 Concurrency, Idempotency, and Rate Limits

| API signal | Chrome |
|---|---|
| `409 CONCURRENCY_VERSION_MISMATCH` | Banner: reload the current server version. The form keeps the user's typed draft in a side panel so they can re-apply it. No silent overwrite. |
| `428 PRECONDITION_VERSION_REQUIRED` | Client bug surface in development logs; the user sees a retry that resends with `If-Match`. |
| `Idempotency-Key` | Generated once per user gesture (publish, approve, domain register, checkout, export, deletion) and reused if the request is retried. |
| `429` and `RateLimit-*` headers | Disable the action and show the earliest retry time from the header. The field values stay on screen. |
| RFC 9457 `application/problem+json` | Show `title` and field errors from `validation_errors`. Omit internal exception text. |

### 5.4 Entitlement Gates

`GET .../billing/entitlements` supplies boolean and integer capabilities (`CUSTOM_DOMAIN_ENABLED`, portfolio caps, `AI_MONTHLY_*`, export formats). Locked actions explain the capability key in plain language and link to `SCR-BIL-01`. The copy does not name a price or a tier that the plans payload did not return (`OQ-BILL-01`, `OQ-BILL-02`).

### 5.5 Responsive Shell (`NFR-A11Y-02`)

| Viewport | Shell |
|---|---|
| `320px` to `767px` | Top bar with workspace name. Primary nav in a dialog opened from a button labeled "Menu". Editor sections become a select plus the active panel. |
| `768px` to `1023px` | Collapsed icon rail with accessible names. Panels stack. |
| `1024px` and wider | Persistent labeled rail. Portfolio and resume studios use a list plus canvas split. |

Focus moves to the dialog when the mobile menu opens and returns to the menu button when it closes. The skip link "Skip to content" is the first focusable control in every authenticated layout.

---

## 6. Navigation Invariants for Publishing and AI

1. A badge on AI inbox and on the field that owns a `PENDING_REVIEW` suggestion uses text ("Suggestion waiting") plus an icon. Color is not the only signal.
2. Publish lives on `SCR-PUB-01`, reached from the portfolio canvas. The canvas preview is labeled "Draft preview" and uses `Cache-Control: private`.
3. Public site routes never link into `/workspaces/...` with a session. A small "Edit in studio" control renders only when the APP host layout, not the public renderer, is mounted.
4. Logout (`POST /api/v1/auth/logout`) returns to `/login` and drops in-memory CSRF and any dirty-draft warning state.

---

## 7. Open Navigation Seams

| Question | UI behavior while `Open` |
|---|---|
| `OQ-PROD-01` | Host labels read from runtime `{platform-domain}` configuration. |
| `OQ-PROD-04` | Shell chrome ships in English. Profile and date fields accept Unicode and `YYYY-MM` (`DOC-P6-03`). |
| `OQ-WS-01` | OAuth buttons render from the enabled-provider list. |
| `OQ-WS-02` | Switcher lists memberships. Extra personal workspace creation follows `POST /workspaces`. |
| `OQ-WS-03` | Primary profile route is the default. A multi-profile index appears only when the API returns multiple profiles. |
| `OQ-WS-04` | Members, invitations, and comments nav items follow permissions. |
| `OQ-B2B-04` | Org shell exists. Empty organizations hide the entry. |
| `OQ-UX-03` | Color mode and density controls exist (`DOC-P6-02`). The first-run default stays unset by this spec. |
