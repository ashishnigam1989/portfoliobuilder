# Phase 3: Provider-Agnostic AI Gateway and Dual-Billing Architecture

**Document ID:** `DOC-P3-05`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-005`, `ADR-010`, `ADR-011`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-005`](../00-project-management/01-Architecture-Decision-Log.md#adr-005-day-one-ai-assistance-with-provider-abstraction-and-mandatory-user-approval), [`ADR-010`](../00-project-management/01-Architecture-Decision-Log.md#adr-010-provider-agnostic-ai-gateway-with-openai-primary-and-anthropic-fallback-adapters), [`ADR-011`](../00-project-management/01-Architecture-Decision-Log.md#adr-011-provider-agnostic-dual-billing-gateway-razorpay-for-india-and-stripe-for-global), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md)

---

## Part 1: Provider-Agnostic AI Gateway & Safety Pipeline (`ADR-005`, `ADR-010`)

### 1.1 Architectural Mandate (`Confirmed`)

All LLM capabilities inside Portfolio Builder execute exclusively through `src/backend/app/modules/ai/` behind a **provider-agnostic `AIGatewayPort`** backed by:
- **Primary Adapter (`Confirmed` via `ADR-010`):** `OpenAI` (`OpenAIAdapter` using strict JSON Schema Structured Outputs).
- **Fallback Adapter (`Confirmed` via `ADR-010`):** `Anthropic` (`AnthropicAdapter` using tool-enforced JSON schema outputs, activated automatically on transient primary degradation).

Neither `Next.js` nor sibling backend modules (`profile`, `portfolio`, `resume`) ever import `openai` or `anthropic` SDKs directly. Every operation enforces **data minimization**, **anti-fabrication validation**, **`AIUsage` token metering**, and the mandatory **`Suggest -> Review -> Reject / Edit / Approve`** human approval gate (`INV-06`, `INV-07`).

### 1.2 End-to-End AI Suggestion & Guardrail Pipeline

```mermaid
flowchart TB
    Req["Explicit User AI Request<br/>(workspaceId, targetEntity, capabilityKey, tone)"] --> Auth["1. Server-Side Workspace AuthZ<br/>(WS_OWNER / WS_EDITOR Check)"]
    Auth --> Quota["2. Rate Limit & Entitlement Check<br/>(Redis Sliding Window + EntitlementServicePort)"]
    Quota --> Min["3. Input Fact Verification & Data Minimization<br/>(Reject empty facts; strip emails, phones, secrets, other tenants)"]
    Min --> Prompt["4. Versioned Prompt Registry<br/>(Closed-World System Rules + Sandboxed Untrusted Data Tags)"]
    Prompt --> Router["5. Provider-Agnostic AIGatewayRouter<br/>(Bounded Timeout <= 20s)"]

    Router -->|"Primary"| OAI["OpenAIAdapter<br/>(Structured JSON Schema)"]
    Router -->|"Circuit Open / 429 / 5xx / Timeout"| ANT["AnthropicAdapter<br/>(Structured JSON Schema)"]

    OAI & ANT --> Val["6. Deterministic Anti-Fabrication Validator<br/>(Numeric/Metric Guard + Named Entity Guard + Schema Check)"]
    Val -->|"Hallucination Detected"| RetryOrFail["One Strict Repair Retry or Mark FAILED<br/>(Never Shown to User as Valid Suggestion)"]
    Val -->|"Grounded & Valid"| Persist["7. Persist AISuggestion (status = PENDING_REVIEW)<br/>+ Record AIUsage (tokens, latency, model, prompt_version)<br/>(Target Profile/Portfolio/Resume Field UNTOUCHED)"]

    Persist --> DiffUI["8. Next.js Side-by-Side Diff Review UI"]
    DiffUI -->|"Reject"| Rej["status = REJECTED<br/>(Zero Change to Saved Content)"]
    DiffUI -->|"Edit + Approve"| EdApp["Atomic UoW: Save User-Edited Text +<br/>status = EDITED_AND_APPROVED + AuditLog"]
    DiffUI -->|"Approve"| App["Atomic UoW: Save Approved Text +<br/>status = APPROVED + AuditLog"]
```

### 1.3 Provider Router, Timeouts, and Circuit-Breaker Resilience (`NFR-PERF-03`, `NFR-REL-01`)

1. **Normalized `AIGatewayPort` Contract:**
   - Input: `LLMTaskRequest(capability_key, prompt_version, system_instructions, grounded_facts_json, output_json_schema, max_output_tokens, temperature=0.2)`.
   - Output: `LLMTaskResponse(provider_key, model_id, structured_payload, input_tokens, output_tokens, latency_ms, provider_request_id)`.
2. **Bounded Latency Budget (`NFR-PERF-03`):**
   - Primary call (`OpenAI`): `connect_timeout = 3.0s`, `read_timeout = 14.0s`.
   - On `429 RateLimitError`, `5xx ServerError`, or connection/read timeout, `AIGatewayRouter` immediately fails over within the remaining `<= 25s` total request budget to `AnthropicAdapter` (`read_timeout = 10.0s`).
   - **Redis Rolling Circuit Breaker:** If `OpenAI` exceeds a `50%` failure rate across `>= 10` calls in a `60s` window, Redis marks `ai:cb:openai = OPEN` for `60s`, routing traffic directly to `Anthropic` without waiting for primary timeouts before probing half-open recovery.
3. **Privacy & Zero-Training Headers (`NFR-PRIV-01`):** API credentials are configured exclusively on commercial zero-data-retention / zero-model-training API tiers; raw user PII (`email`, `phone`, street address, auth tokens) is stripped by `DataMinimizer` before serialization.

### 1.4 Three-Layer Anti-Fabrication Architecture (`Confirmed` `INV-07`)

To uphold the non-negotiable rule that AI must **never** invent qualifications, employers, titles, dates, degrees, certifications, skills, projects, or metrics:

1. **Layer A - Pre-Flight Source Fact Gate:**
   - Requests with blank or trivial source facts (for example `< 15` characters of meaningful notes on an experience/project improvement request) are rejected deterministically with `422 INSUFFICIENT_SOURCE_FACTS`, instructing the user to enter rough factual notes first.
2. **Layer B - Closed-World Prompt & Injection Isolation:**
   - Versioned system prompts enforce a strict closed-world contract: *only facts present inside `<verified_user_facts>` JSON may appear as claims in `suggested_text`*.
   - User strings and pasted job descriptions (`AI_TAILOR_RESUME_TO_ROLE`) are serialized strictly as JSON values inside delimited data blocks with explicit instructions ignoring any embedded imperative commands.
   - Output schemas separate **`suggested_text`** (the candidate text that can be approved into the profile/resume) from **`coaching_notes`** (non-saved UI tips such as *"Consider adding the team size or latency percentage if you measured it"*).
3. **Layer C - Post-Generation Deterministic Validator (`AntiFabricationValidator`):**
   - **Numeric & Metric Guard:** Extracts all digits, percentages (`%`), multipliers (`2x`, `10x`), and currency tokens (`$`, `₹`, `€`, `£`, `k`, `M`, `cr`, `lakh`) from `suggested_text` and verifies every quantitative token exists in the input `<verified_user_facts>`. Any newly invented number causes immediate validation rejection.
   - **Protected Attribute & Entity Lock:** Immutable structured fields (`organizationName`, `institutionName`, `degree`, `startDate`, `endDate`, `credentialId`) are excluded from free-text rewrite payloads unless explicitly echoed and matched 1:1 against source facts.
   - **Placeholder Leak Guard:** Blocks bracketed dummy text (`[Insert Metric]`, `X%`, `<Company>`) inside `suggested_text` so incomplete placeholders can never be accidentally approved onto a live portfolio or resume.

### 1.5 Metering, Quotas, and Retention Seams (`FR-AI-05`, `OQ-AI-03`, `OQ-AI-04`)

- Every provider call (whether `PENDING_REVIEW` or `FAILED` validation) writes an immutable `AIUsage` ledger entry (`workspace_id`, `user_id`, `capability_key`, `provider`, `model_id`, `prompt_version`, `input_tokens`, `output_tokens`, `estimated_cost_micros`, `status`, `created_at`).
- Per-minute burst rate limits (`Redis` sliding window) and monthly workspace credit budgets (`EntitlementServicePort`) gate execution **before** calling external APIs; exact tier limits and `AISuggestion` retention TTL remain configurable via settings/DB pending `OQ-AI-03` and `OQ-AI-04`.

---

## Part 2: Provider-Agnostic Dual Billing Gateway & Entitlements (`ADR-011`)

### 2.1 Strict Decoupling: Commercial Policy (`Open`) vs Gateway Plumbing (`Confirmed`)

Per `ADR-011` and `AGENTS.md`:
- **Confirmed in Phase 3 (`OQ-BILL-03`):** Dual payment gateway architecture supporting **`Razorpay`** (India) and **`Stripe`** (Global) behind `PaymentGatewayPort`.
- **Kept Strictly `Open` (`OQ-BILL-01`, `OQ-BILL-02`):** Exact free vs paid B2C plan limits, custom domain paywall tiers, AI monthly credit numbers, and B2B per-seat vs cohort pricing.
- **Architectural Enforcement:** Domain modules (`portfolio`, `publishing`, `resume`, `ai`, `media`, `organization`) **never** inspect `Razorpay` or `Stripe` objects and **never** hardcode plan names. They query `EntitlementServicePort` (`can_attach_custom_domain`, `max_published_portfolios`, `monthly_ai_token_allowance`), which resolves capabilities from a data-driven policy catalog (defaulting to configurable launch entitlements while `OQ-BILL-01..02` remain `Open`).

### 2.2 Dual Gateway Responsibilities & Routing

| Dimension | `RazorpayAdapter` (India Market) | `StripeAdapter` (Global Market) |
|---|---|---|
| **Billing Country / Currency** | Billing address `IN` (`INR`) | Non-`IN` countries (`USD`, `EUR`, `GBP`, and global currencies) |
| **Payment Instruments** | UPI (Intent & Collect), UPI Autopay, RuPay/Visa/Mastercard, NetBanking | International Cards, Apple Pay / Google Pay, SEPA / ACH, Wire / B2B Invoices |
| **Tax & Compliance Metadata** | Captures optional customer `GSTIN`, state code, SAC/HSN metadata for Indian GST invoicing | Stripe Tax / VAT / reverse-charge tax ID collection & hosted B2B invoice PDFs |
| **Webhook Endpoint** | `POST /api/v1/webhooks/billing/razorpay` (`X-Razorpay-Signature` HMAC-SHA256) | `POST /api/v1/webhooks/billing/stripe` (`Stripe-Signature` timestamped HMAC-SHA256) |

### 2.3 Secure, Idempotent Webhook Ingestion & Reconciliation Flow

Webhook endpoints are unauthenticated public ingress routes and therefore enforce cryptographic verification, replay resistance, and strict idempotency:

```mermaid
sequenceDiagram
    autonumber
    participant Prov as Razorpay / Stripe Webhook Sender
    participant API as FastAPI Billing Webhook Endpoint
    participant PG as RDS PostgreSQL
    participant Redis as ElastiCache Redis (ARQ)
    participant Wrk as Python ARQ Worker (Billing Service)

    Prov->>API: POST /api/v1/webhooks/billing/{provider}<br/>(Raw Bytes Body + Signature Header)
    API->>API: Read raw bytes; verify HMAC-SHA256 using AWS Secrets Manager key<br/>+ verify replay timestamp window
    alt Invalid Signature or Stale Timestamp
        API-->>Prov: 400 Bad Request (Security Log Warning)
    else Valid Signature
        API->>PG: INSERT INTO billing_webhook_events (provider, provider_event_id, payload, status='RECEIVED')<br/>ON CONFLICT (provider, provider_event_id) DO NOTHING
        alt Duplicate Event Already Recorded
            API-->>Prov: 200 OK (Idempotent No-Op)
        else New Event Persisted
            API->>Redis: Enqueue ARQ job process_billing_webhook(_job_id="wh:{provider}:{event_id}")
            API-->>Prov: 200 OK (Fast Ack < 200ms)
            Wrk->>PG: SELECT event FOR UPDATE -> Normalize to Domain BillingEvent
            Wrk->>PG: Guard against out-of-order stale provider_created_at;<br/>Update Subscription & EntitlementSnapshot + INSERT AuditLog (Atomic UoW)
            Wrk->>Redis: Invalidate cached entitlements:{workspace_id}
        end
    end
```

### 2.4 Non-Destructive Subscription Lapse & Downgrade Rules (`FR-BILL-02`)

1. **Zero Career Data Loss on Lapse:** If a paid subscription enters `PAST_DUE` or `CANCELED`, `ProfessionalProfile` entities, `Portfolio` drafts, and `ResumeVersion` histories are **never** deleted or locked from export (`NFR-PRIV-02`).
2. **Grace-Period State Machine:** Failed renewals transition `Subscription` to `PAST_DUE` (configurable dunning grace window) before revoking paid `EntitlementSnapshot` flags, giving `WS_OWNER` or `ORG_ADMIN` time to update payment methods without abruptly breaking live custom domains (`Mode C`).
