# Phase 5: AI Gateway, S3 Presigned Media, Dual Billing Webhooks, and Platform Operations APIs

**Document ID:** `DOC-P5-05`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-003`, `ADR-005`, `ADR-009`, `ADR-010`, `ADR-011`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-API-Architecture-and-OpenAPI-Standards.md`](01-API-Architecture-and-OpenAPI-Standards.md), [`05-AI-Gateway-and-Dual-Billing-Architecture.md`](../03-system-architecture/05-AI-Gateway-and-Dual-Billing-Architecture.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md), [`04-JSONB-Contracts-and-Schema-Evolution.md`](../04-database-design/04-JSONB-Contracts-and-Schema-Evolution.md)

---

## 1. Grounded AI Suggestion & Mandatory Human-Review APIs (`ai` Module, `ADR-005`, `ADR-010`)

### 1.1 Non-Negotiable API Invariants (`INV-06`, `INV-07`)

1. **Suggestions Never Auto-Overwrite Career Data (`INV-06`):** `POST /api/v1/workspaces/{workspace_id}/ai/suggestions` writes **only** to `ai_suggestions` (`status = 'PENDING_REVIEW'`) and `ai_usage_ledger`. Target `ProfessionalProfile`, `Portfolio` override, and `Resume` override rows remain untouched until an explicit `approve` or `edit-and-approve` request succeeds.
2. **Pre-Validation Before Surfacing (`INV-07`):** Even when clients subscribe to Server-Sent Events (`GET .../events`) for live pipeline stage updates, **raw unvalidated LLM token streams are never sent to the browser before `AntiFabricationValidator` verifies numeric, entity, and placeholder grounding** (`DOC-P3-05` Sec. 1.4). If validation fails after one repair retry, the suggestion transitions to `FAILED` (`422 AI_FABRICATION_BLOCKED`) and ungrounded text never enters `PENDING_REVIEW`.
3. **Dual Optimistic Concurrency on Approval:** `approve` and `edit-and-approve` verify **both** `suggestion_version` (preventing double-approval) **and** `target_expected_version` (preventing silent overwrite if the user edited the underlying `Experience` or `Profile` field in another tab while reviewing the suggestion).

### 1.2 Endpoint Summary Table (`ai` Module)

| Method & Path | `operationId` | Permission | Rate Bucket | Success | Tables Accessed (`DOC-P4-02` Sec. 8) |
|---|---|---|---|---|---|
| `POST /api/v1/workspaces/{workspace_id}/ai/suggestions` | `ai_create_suggestion` | `ai:generate` + `Idempotency-Key` | `rl:ai:generate` (`10 / 60s`) | `201 Created` (sync) / `202 Accepted` (async) | `ai_prompt_templates`, `ai_suggestions`, `ai_usage_ledger` (+ reads via `ProfileFacade`/`ResumeFacade`) |
| `GET /api/v1/workspaces/{workspace_id}/ai/suggestions` | `ai_list_suggestions` | `profile:read` | `rl:studio:read` | `200 OK` (`CursorPage`) | `ai_suggestions` |
| `GET /api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}` | `ai_get_suggestion` | `profile:read` | `rl:studio:read` | `200 OK` | `ai_suggestions` |
| `GET /api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/events` | `ai_stream_suggestion_events` | `profile:read` | `rl:studio:read` | `200 OK` (`text/event-stream`) | Streams stage transitions (`REQUESTED -> FALLBACK_SWITCH -> VALIDATING -> PENDING_REVIEW / FAILED`) |
| `POST /api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/approve` | `ai_approve_suggestion` | `ai:decide` + `Idempotency-Key` | `rl:studio:write` | `200 OK` | Atomic UoW: `ai_suggestions` (`APPROVED`) + target table via owning facade + `audit_logs` |
| `POST /api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/edit-and-approve` | `ai_edit_and_approve_suggestion` | `ai:decide` + `Idempotency-Key` | `rl:studio:write` | `200 OK` | Atomic UoW: `ai_suggestions` (`EDITED_AND_APPROVED`) + target table via owning facade + `audit_logs` |
| `POST /api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/reject` | `ai_reject_suggestion` | `ai:decide` | `rl:studio:write` | `200 OK` | `ai_suggestions` (`REJECTED`; zero target mutation) |
| `GET /api/v1/workspaces/{workspace_id}/ai/usage` | `ai_get_usage_summary` | `workspace:read` | `rl:studio:read` | `200 OK` | `ai_usage_ledger` + `EntitlementServicePort` (`OQ-AI-03`) |
| `GET /api/v1/workspaces/{workspace_id}/ai/usage/ledger` | `ai_list_usage_ledger` | `workspace:read` | `rl:studio:read` | `200 OK` (`CursorPage`) | `ai_usage_ledger` |

### 1.3 Detailed AI Lifecycle Sequence & Payloads (`UJ-03`)

```mermaid
sequenceDiagram
    autonumber
    actor User as Workspace User (WS_OWNER)
    participant API as FastAPI AI Module
    participant OAI as OpenAI (Primary Adapter)
    participant ANT as Anthropic (Fallback Adapter)
    participant PG as RDS PostgreSQL

    User->>API: POST /api/v1/workspaces/{wsId}/ai/suggestions<br/>{capability_key: "AI_POLISH_EXPERIENCE_BULLETS", target_entity_id: "...", tone_preset: "ACTION_ORIENTED"}
    API->>PG: Verify ai:generate + EntitlementServicePort + >= 15 chars source facts
    API->>OAI: Minimized AISourceFactsV1 (Zero email/phone/tokens)
    alt OpenAI 429 / 5xx / Timeout / Circuit Open
        OAI-->>API: Transient Failure
        API->>ANT: Automatic Failover to AnthropicAdapter
        ANT-->>API: Structured JSON Response
    else OpenAI Healthy
        OAI-->>API: Structured JSON Response
    end
    API->>API: Run AntiFabricationValidator (Numeric/Metric + Entity + Placeholder Check)
    API->>PG: Supersede prior PENDING_REVIEW on same field;<br/>INSERT ai_suggestions(status='PENDING_REVIEW') + INSERT ai_usage_ledger
    API-->>User: 201 Created (Original vs Suggested Diff + Coaching Tips)

    User->>API: POST /api/v1/workspaces/{wsId}/ai/suggestions/{id}/edit-and-approve<br/>{suggestion_version: 1, target_expected_version: 3, edited_payload: {...}}
    API->>PG: Atomic UoW: Verify versions -> ProfileFacade.apply_approved_ai_text(...)<br/>+ UPDATE ai_suggestions(status='EDITED_AND_APPROVED') + INSERT audit_logs
    API-->>User: 200 OK (Updated target version = 4)
```

#### A. Request AI Suggestion (`POST /api/v1/workspaces/{workspace_id}/ai/suggestions`)

**Request (`Idempotency-Key: 41a2b3c4-d5e6-4f7a-8b9c-0d1e2f3a4b5c`):**

```json
{
  "capability_key": "AI_POLISH_EXPERIENCE_BULLETS",
  "target_domain": "PROFILE",
  "target_parent_id": "0193df50-0004-7000-8000-000000000004",
  "target_entity_type": "EXPERIENCE",
  "target_entity_id": "0193df71-0001-7000-8000-000000000011",
  "target_field_key": "highlights",
  "tone_preset": "ACTION_ORIENTED",
  "execution_mode": "SYNC_WITH_FALLBACK"
}
```

**Response (`201 Created`, target `Experience` row in PostgreSQL remains unchanged):**

```json
{
  "id": "0193df91-1000-7000-8000-000000001000",
  "status": "PENDING_REVIEW",
  "capability_key": "AI_POLISH_EXPERIENCE_BULLETS",
  "target": {
    "target_domain": "PROFILE",
    "target_parent_id": "0193df50-0004-7000-8000-000000000004",
    "target_entity_type": "EXPERIENCE",
    "target_entity_id": "0193df71-0001-7000-8000-000000000011",
    "target_field_key": "highlights",
    "captured_target_version": 3
  },
  "original_facts": {
    "immutable_anchors": {
      "role_title": "Backend Engineering Intern",
      "organization_name": "Acme Payments",
      "start_year_month": "2025-05"
    },
    "highlights": [
      {
        "highlight_id": "0193df72-0001-7000-8000-000000000101",
        "text": "Built webhook retry worker in Python and reduced failed reconciliations across 3 gateways."
      }
    ]
  },
  "suggested_payload": {
    "schema_version": 1,
    "value_kind": "HIGHLIGHT_LIST",
    "highlights": [
      {
        "highlight_id": "0193df72-0001-7000-8000-000000000101",
        "suggested_text": "Engineered an asynchronous Python webhook retry worker, reducing failed payment reconciliations across 3 gateway integrations."
      }
    ]
  },
  "coaching_notes": {
    "schema_version": 1,
    "tips": [
      "If you measured the exact reconciliation failure reduction or daily webhook volume, consider adding that factual metric manually."
    ]
  },
  "validation_report": {
    "schema_version": 1,
    "passed": true,
    "numeric_tokens_in_source": ["3"],
    "numeric_tokens_in_output": ["3"],
    "invented_numbers_blocked": [],
    "placeholder_tokens_blocked": [],
    "protected_entity_mismatch": [],
    "repair_retry_used": false
  },
  "provider_metadata": {
    "provider_key": "OPENAI",
    "is_fallback": false,
    "prompt_version": "v1.0.0"
  },
  "expires_at": "2027-01-18T15:20:00Z",
  "version": 1,
  "created_at": "2026-12-19T15:20:00Z"
}
```

#### B. Approve / Edit-and-Approve / Reject Payloads

**1. Verbatim Approve (`POST .../ai/suggestions/{suggestion_id}/approve`):**

```json
{
  "suggestion_version": 1,
  "target_expected_version": 3
}
```

**2. Edit + Approve (`POST .../ai/suggestions/{suggestion_id}/edit-and-approve`):**

```json
{
  "suggestion_version": 1,
  "target_expected_version": 3,
  "edited_payload": {
    "schema_version": 1,
    "value_kind": "HIGHLIGHT_LIST",
    "highlights": [
      {
        "highlight_id": "0193df72-0001-7000-8000-000000000101",
        "text": "Engineered an async Python webhook retry worker that reduced failed reconciliations across 3 payment gateways."
      }
    ]
  }
}
```

**3. Reject (`POST .../ai/suggestions/{suggestion_id}/reject`):**

```json
{
  "suggestion_version": 1,
  "rejection_reason": "PREFER_ORIGINAL_VOICE"
}
```

---

## 2. Validated S3 Presigned Media Upload & Quarantine APIs (`media` Module, `ADR-009`, `NFR-SEC-04`)

User files never buffer through `Next.js` or `FastAPI` worker RAM. FastAPI mints constrained `S3` presigned `PUT` URLs (`<= 20 MiB`, locked `Content-Type` & `Content-Length`) into a private staging prefix, and `ARQ` (`validate_and_finalize_media`) verifies magic bytes, image dimensions, EXIF stripping, and macro/script safety before marking the asset `READY_PRIVATE`.

### 2.1 Endpoint Summary Table

| Method & Path | `operationId` | Permission | Success | Tables Accessed (`DOC-P4-02` Sec. 9) |
|---|---|---|---|---|
| `POST /api/v1/workspaces/{workspace_id}/media/upload-intents` | `media_create_upload_intent` | `media:write` + `Idempotency-Key` | `201 Created` | `media_assets` (`PENDING_UPLOAD`) + `EntitlementServicePort` (`MEDIA_STORAGE_BYTES`) |
| `POST /api/v1/workspaces/{workspace_id}/media/{media_id}/complete` | `media_complete_upload` | `media:write` | `202 Accepted` | `media_assets` (`VALIDATING`) + `ARQ` `validate_and_finalize_media` |
| `GET /api/v1/workspaces/{workspace_id}/media` | `media_list_assets` | `media:read` | `200 OK` (`CursorPage`) | `media_assets` |
| `GET /api/v1/workspaces/{workspace_id}/media/{media_id}` | `media_get_asset` | `media:read` | `200 OK` | `media_assets` (surfaces `READY_PRIVATE`, `REJECTED_SECURITY`, `QUARANTINED`) |
| `GET /api/v1/workspaces/{workspace_id}/media/{media_id}/download-url` | `media_get_private_download_url` | `media:read` | `200 OK` | `media_assets` (`status == 'READY_PRIVATE'` required) -> `60s` S3 Presigned `GET` |
| `DELETE /api/v1/workspaces/{workspace_id}/media/{media_id}` | `media_delete_asset` | `media:write` | `204 No Content` | `media_assets` (`DELETED`), checks `published_media_pins` + `ARQ` `purge_deleted_media` |

#### Upload Intent Creation (`POST /api/v1/workspaces/{workspace_id}/media/upload-intents`)

**Request:**

```json
{
  "purpose": "PROJECT_VISUAL",
  "original_filename": "distributed-cache-architecture.webp",
  "declared_mime_type": "image/webp",
  "size_bytes": 418920
}
```

**Response (`201 Created`):**

```json
{
  "media_id": "0193df92-2000-7000-8000-000000002000",
  "status": "PENDING_UPLOAD",
  "upload_method": "PUT",
  "presigned_upload_url": "https://s3.ap-south-1.amazonaws.com/pb-prod-private/workspaces/0193df50.../staging/0193df92...?X-Amz-Expires=300&...",
  "required_headers": {
    "Content-Type": "image/webp",
    "Content-Length": "418920"
  },
  "expires_at": "2026-12-19T15:30:00Z"
}
```
*(Allowed `declared_mime_type` by `purpose`: `image/jpeg`, `image/png`, `image/webp` for `AVATAR | PROJECT_VISUAL | CERT_BADGE | OG_IMAGE | TESTIMONIAL_AVATAR`; `application/pdf` and `application/vnd.openxmlformats-officedocument.wordprocessingml.document` for `RESUME_IMPORT_DOC`. SVG and HTML uploads are strictly forbidden per `NFR-SEC-04`.)*

---

## 3. Dual Billing Gateway (`Razorpay` + `Stripe`) & Idempotent Webhook APIs (`billing` Module, `ADR-011`)

### 3.1 Commercial Policy Guardrail (`OQ-BILL-01`, `OQ-BILL-02`)
All endpoints below expose row-driven `billing_plans` and `plan_entitlements` (`BOOLEAN | INTEGER_CAP | UNLIMITED`, `DOC-P4-02` Sec. 10.1) without hardcoding commercial paywalls while `OQ-BILL-01` and `OQ-BILL-02` remain `Open`.

*(Route Naming Note: `/api/v1/webhooks/razorpay` and `/api/v1/webhooks/stripe` finalize the logical webhook paths referenced in `ADR-011` / `DOC-P3-05` under the top-level `/api/v1/webhooks/` ingress router.)*

### 3.2 Endpoint Summary Table

| Method & Path | `operationId` | Auth / Guard | Success | Tables Accessed (`DOC-P4-02` Sec. 10) |
|---|---|---|---|---|
| `GET /api/v1/billing/plans` | `billing_list_plans` | Public / Cookie (`?plan_scope=B2C_WORKSPACE`) | `200 OK` | `billing_plans`, `plan_entitlements` |
| `GET /api/v1/workspaces/{workspace_id}/billing/entitlements` | `billing_get_workspace_entitlements` | `workspace:read` | `200 OK` | Redis `ent:ws:*` -> `subscriptions`, `plan_entitlements`, `workspace_entitlement_overrides` |
| `GET /api/v1/workspaces/{workspace_id}/billing/subscription` | `billing_get_workspace_subscription` | `billing:manage_workspace` | `200 OK` | `subscriptions`, `billing_plans` |
| `POST /api/v1/workspaces/{workspace_id}/billing/checkout-sessions` | `billing_create_workspace_checkout` | `billing:manage_workspace` + `Idempotency-Key` | `201 Created` | `subscriptions`, `billing_plans`, `audit_logs` -> `RazorpayAdapter` (`IN`) / `StripeAdapter` (Global) |
| `POST /api/v1/workspaces/{workspace_id}/billing/portal-sessions` | `billing_create_workspace_portal` | `billing:manage_workspace` | `200 OK` | `subscriptions` -> Stripe Billing Portal / Razorpay Mandate Management link |
| `POST /api/v1/workspaces/{workspace_id}/billing/subscription/cancel` | `billing_cancel_workspace_subscription` | `billing:manage_workspace` + `If-Match` | `200 OK` | `subscriptions` (`cancel_at_period_end = TRUE`), `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/billing/invoices` | `billing_list_workspace_invoices` | `billing:manage_workspace` | `200 OK` (`CursorPage`) | `billing_invoices` |
| `GET / POST .../organizations/{organization_id}/billing/*` | `billing_*_org_*` | `billing:manage_org` (`ORG_ADMIN`) | `200` / `201` | B2B `subscriptions` (`billing_scope = 'ORGANIZATION'`), `billing_invoices` (`OQ-BILL-02`) |
| `POST /api/v1/webhooks/razorpay` | `billing_webhook_razorpay` | Raw-Body `X-Razorpay-Signature` HMAC-SHA256 | `200 OK` | `payment_webhook_events` (`ON CONFLICT DO NOTHING`) + `ARQ` `process_billing_webhook` |
| `POST /api/v1/webhooks/stripe` | `billing_webhook_stripe` | Raw-Body `Stripe-Signature` Timestamped HMAC-SHA256 | `200 OK` | `payment_webhook_events` (`ON CONFLICT DO NOTHING`) + `ARQ` `process_billing_webhook` |

### 3.3 Checkout Session & Raw-Body Webhook Contracts

#### Dual-Gateway Checkout Initiation (`POST /api/v1/workspaces/{workspace_id}/billing/checkout-sessions`)

**Request (India UPI / Card / GST Checkout routed to `RazorpayAdapter`):**

```json
{
  "plan_code": "PRO_CAREER_CANDIDATE",
  "billing_country_code": "IN",
  "currency_code": "INR",
  "tax_identifier": {
    "schema_version": 1,
    "tax_id_type": "IN_GSTIN",
    "tax_id_value": "29ABCDE1234F1Z5",
    "state_code": "KA"
  },
  "success_return_url": "https://app.portfoliobuilder.example/workspaces/0193df50.../billing?checkout=success",
  "cancel_return_url": "https://app.portfoliobuilder.example/workspaces/0193df50.../billing?checkout=canceled"
}
```

**Response (`201 Created`):**

```json
{
  "payment_provider": "RAZORPAY",
  "provider_session_or_subscription_id": "sub_P9kL8mN7qR6sT5",
  "checkout_url": "https://api.razorpay.com/v1/t/sub_P9kL8mN7qR6sT5",
  "expires_at": "2026-12-19T16:00:00Z"
}
```

#### Webhook Verification Rules (`POST /api/v1/webhooks/razorpay` & `POST /api/v1/webhooks/stripe`)
1. **Raw Byte Verification:** FastAPI reads exact unparsed `await request.body()` (`<= 256 KiB` cap) **before** JSON deserialization so whitespace normalization never invalidates cryptographic signatures.
   - **Razorpay:** Computes `HMAC-SHA256(RAZORPAY_WEBHOOK_SECRET, raw_body)` and compares via `hmac.compare_digest` against `X-Razorpay-Signature`; extracts `X-Razorpay-Event-Id` (required) + `created_at` (`<= 300s` skew warning / monotonic `last_provider_event_at` guard).
   - **Stripe:** Parses `Stripe-Signature` (`t=<unix_ts>,v1=<hex>`), rejects `abs(now - t) > 300s` (`400 WEBHOOK_SIGNATURE_INVALID`), and verifies `HMAC-SHA256(STRIPE_WEBHOOK_SECRET, f"{t}.{raw_body}")`.
2. **Idempotent Fast-Ack (`< 200 ms`):** Executes `INSERT INTO payment_webhook_events (payment_provider, provider_event_id, ...) VALUES (...) ON CONFLICT (payment_provider, provider_event_id) DO NOTHING RETURNING id`. Duplicate deliveries immediately return `200 OK` `{ "received": true, "duplicate": true }`; new events enqueue `process_billing_webhook` on `arq:queue:critical` and return `200 OK` `{ "received": true, "duplicate": false }`.

---

## 4. Abuse Moderation, System Reservations, Support Diagnostics, Audit & Health Probes

### 4.1 Endpoint Summary Table (`admin`, `audit`, & Infrastructure Health)

| Method & Path | `operationId` | Owning Module | Required Auth & Headers | Success | Tables Accessed (`DOC-P4-02` Sec. 11) |
|---|---|---|---|---|---|
| `POST /api/v1/public/abuse-reports` | `admin_submit_public_abuse_report` | `16. admin` | Public (`rl:public:beacon` `5 / 60m`) | `202 Accepted` | `moderation_cases` (`OPEN`), resolves target via `slug_reservations` / `custom_domains` |
| `GET /api/v1/admin/moderation-cases` | `admin_list_moderation_cases` | `16. admin` | `platform:admin` + Step-Up + Admin Headers | `200 OK` (`CursorPage`) | `moderation_cases`, `audit_logs` |
| `GET /api/v1/admin/moderation-cases/{case_id}` | `admin_get_moderation_case` | `16. admin` | `platform:admin` + Step-Up + Admin Headers | `200 OK` | `moderation_cases`, `portfolios`, `audit_logs` |
| `POST /api/v1/admin/moderation-cases/{case_id}/actions` | `admin_action_moderation_case` | `16. admin` | `platform:admin` + Step-Up + Admin Headers + `If-Match` | `200 OK` | `moderation_cases`, `portfolios` (`SUSPENDED_MODERATION`), `audit_logs` + urgent cache purge |
| `GET /api/v1/admin/reserved-handles` | `admin_list_reserved_handles` | `16. admin` | `platform:support_read` + Step-Up + Admin Headers | `200 OK` (`CursorPage`) | `system_reserved_handles` |
| `POST /api/v1/admin/reserved-handles` | `admin_create_reserved_handle` | `16. admin` | `platform:admin` + Step-Up + Admin Headers | `201 Created` | `system_reserved_handles`, `audit_logs` |
| `DELETE /api/v1/admin/reserved-handles/{handle}` | `admin_delete_reserved_handle` | `16. admin` | `platform:admin` + Step-Up + Admin Headers | `204 No Content` | `system_reserved_handles` (rejects `is_system_locked = TRUE`), `audit_logs` |
| `POST /api/v1/admin/templates` | `admin_create_template` | `16. admin` -> `8. templates` | `platform:admin` + Step-Up + Admin Headers | `201 Created` | `templates`, `audit_logs` (`FR-ADM-01`) |
| `POST /api/v1/admin/templates/{template_id}/versions` | `admin_publish_template_version` | `16. admin` -> `8. templates` | `platform:admin` + Step-Up + Admin Headers | `201 Created` | `template_versions`, `templates` (`latest_version_id`), `audit_logs` |
| `PATCH /api/v1/admin/templates/{template_id}` | `admin_update_template_status` | `16. admin` -> `8. templates` | `platform:admin` + Step-Up + Admin Headers + `If-Match` | `200 OK` | `templates` (`ACTIVE | DEPRECATED | ARCHIVED`), `audit_logs` |
| `GET /api/v1/admin/ai/prompt-templates` | `admin_list_ai_prompt_templates` | `16. admin` -> `14. ai` | `platform:support_read` + Step-Up + Admin Headers | `200 OK` | `ai_prompt_templates` |
| `POST /api/v1/admin/ai/prompt-templates` | `admin_register_ai_prompt_version` | `16. admin` -> `14. ai` | `platform:admin` + Step-Up + Admin Headers | `201 Created` | `ai_prompt_templates`, `audit_logs` |
| `PUT /api/v1/admin/workspaces/{workspace_id}/entitlement-overrides/{capability_key}` | `admin_upsert_entitlement_override` | `16. admin` -> `6. billing` | `platform:admin` + Step-Up + Admin Headers | `200 OK` | `workspace_entitlement_overrides`, `audit_logs` + Redis `DEL ent:ws:*` |
| `DELETE /api/v1/admin/workspaces/{workspace_id}/entitlement-overrides/{capability_key}` | `admin_delete_entitlement_override` | `16. admin` -> `6. billing` | `platform:admin` + Step-Up + Admin Headers | `204 No Content` | `workspace_entitlement_overrides`, `audit_logs` + Redis `DEL ent:ws:*` |
| `GET /api/v1/support/workspaces/{workspace_id}/diagnostics` | `admin_support_get_workspace_diagnostics` | `16. admin` | `platform:support_read` + Step-Up + Admin Headers (`SET TRANSACTION READ ONLY`) | `200 OK` | `workspaces`, `portfolios`, `custom_domains`, `domain_verification_attempts`, `ai_usage_ledger` (aggregates), `audit_logs` (records inspection) |
| `GET /api/v1/workspaces/{workspace_id}/audit-logs` | `audit_list_workspace_logs` | `1. audit` | `audit:read_workspace` | `200 OK` (`CursorPage`) | `audit_logs` (partitioned) |
| `GET /api/v1/organizations/{organization_id}/audit-logs` | `audit_list_org_logs` | `1. audit` | `org:manage` | `200 OK` (`CursorPage`) | `audit_logs` |
| `GET /api/v1/admin/audit-logs` | `audit_search_global_logs` | `1. audit` | `platform:support_read` + Step-Up + Admin Headers | `200 OK` (`CursorPage`) | `audit_logs` (`ix_audit_logs_metadata_gin`) |
| `GET /health/live` | `health_liveness` | `core` | Unauthenticated (ALB / ECS) | `200 OK` | Zero DB/Redis I/O (`{"status": "alive"}`) |
| `GET /health/ready` | `health_readiness` | `core` | Unauthenticated (ALB / ECS) | `200 OK` / `503` | Bounded `SELECT 1` on `PostgreSQL` + `PING` on `Redis DB 0 & DB 1` |

### 4.2 Emergency Abuse Takedown & Readiness Probe Payloads

#### Emergency Takedown (`POST /api/v1/admin/moderation-cases/{case_id}/actions` - `FR-ADM-02`, `UJ-10`)

**Request (`Headers: Cookie: __Host-pb_session=...; X-CSRF-Token: ...; X-Admin-Ticket-Id: MOD-2026-0094; X-Admin-Reason-Code: ABUSE_MODERATION; If-Match: "v1"`):**

```json
{
  "version": 1,
  "action": "SUSPEND_PORTFOLIO",
  "resolution_justification": "Verified credential-harvesting phishing links hosted on subdomain phish-portal."
}
```

**Response (`200 OK`):**

```json
{
  "case_id": "0193df95-9000-7000-8000-000000009000",
  "case_number": 94,
  "status": "ACTIONED_SUSPENDED",
  "action_taken": "SUSPEND_PORTFOLIO",
  "target_portfolio_id": "0193df60-0999-7000-8000-000000000999",
  "edge_cache_purge_enqueued": true,
  "resolved_at": "2026-12-19T15:35:00Z",
  "version": 2
}
```

#### Readiness Probe (`GET /health/ready`)

**Response (`200 OK`; returns `503 Service Unavailable` if any dependency check fails, with zero internal hostnames or secrets leaked):**

```json
{
  "status": "ready",
  "checks": {
    "postgres": "ok",
    "redis_cache": "ok",
    "redis_queue": "ok"
  },
  "timestamp": "2026-12-19T15:36:00Z"
}
```
