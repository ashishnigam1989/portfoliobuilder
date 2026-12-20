# M6 AI Suggestion Gate

**Document ID:** `DOC-P9-06`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M6` AI suggestion gate  
**Stories:** `STY-M6-01` through `STY-M6-05`  
**Migration:** `0007_m6_ai_suggestion_gate` (`expand`)  
**Last Updated:** 2026-12-21

This note records the sixth Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

A workspace owner can request a suggestion for the four flag-on capabilities: headline, summary, experience bullets, and project description. The request writes an `ai_suggestions` row in `PENDING_REVIEW` and an `ai_usage_ledger` row. It does not change the profile, portfolio override, or resume override.

Review is a second request. Reject leaves the saved field unchanged. Approve writes the suggested text and an audit row in the same transaction. Edit and approve writes the edited text, not the model text, and does not accept coaching notes in the body.

Source notes shorter than 15 characters return `422 AI_INSUFFICIENT_SOURCE_FACTS` before any provider call. A model string that adds a number or an employer absent from the source returns `422 AI_FABRICATION_BLOCKED`. That output is not stored as `PENDING_REVIEW`.

`AI_TAILOR_RESUME_TO_ROLE` stays disabled and returns `403 CAPABILITY_NOT_ENABLED`. Provider calls go through `AIGatewayPort`. Tests and blank API keys use an in-process gateway and do not call OpenAI or Anthropic. Monthly caps and suggestion TTL are settings. The default caps are unset, so this milestone does not choose a commercial quota.

The studio shows current text beside suggested text, with reject, edit, and approve. Closing the review or rejecting it leaves the saved field as it was. After approve, focus moves to the status message.

Publishing still reads the saved profile and overrides. A waiting suggestion does not appear in the public snapshot.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-AI-02` | The four proposed capabilities are the flag-on set. The set is configuration. |
| `OQ-AI-03` | `ai_monthly_request_cap` and `ai_monthly_token_cap` default to unset. Entitlement rows stay `UNLIMITED`. |
| `OQ-AI-04` | `ai_suggestion_ttl_days` defaults to 30 and is read at request time. The screen shows the timestamp it receives. |
| `OQ-RES-04` | `AI_TAILOR_RESUME_TO_ROLE` is seeded inactive and is not in the enabled set. |

## Next milestone

`M7` Admin, audit read, and moderation. Do not start it in this pull request.
