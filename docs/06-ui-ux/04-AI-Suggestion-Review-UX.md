# Phase 6: AI Suggestion Human-Approval Diff UX

**Document ID:** `DOC-P6-04`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-005` and `ADR-010`; Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`05-AI-Media-Billing-and-Admin-APIs.md`](../05-api-design/05-AI-Media-Billing-and-Admin-APIs.md), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md), [`05-AI-Gateway-and-Dual-Billing-Architecture.md`](../03-system-architecture/05-AI-Gateway-and-Dual-Billing-Architecture.md)

---

## 1. Purpose

This document specifies the only path from model output to saved career text: `Existing Content -> AI Request -> AI Suggestion -> Reject / Edit / Approve -> Saved Content` (`ADR-005`, `INV-06`, `UJ-03`).

The review surface is `SCR-AI-02`. The inbox is `SCR-AI-03`. Triggers sit on profile fields (`SCR-AI-01`), portfolio copy overrides, and resume copy overrides. `OQ-AI-02` (which capabilities ship), `OQ-AI-03` (numeric quotas), `OQ-AI-04` (retention), and `OQ-RES-04` (job-description tailoring) stay `Open`. The UI renders capabilities and quotas from the API.

---

## 2. Where Improve Actions Appear

An "Improve with AI" button renders on a field only when all of the following hold:

1. The caller has `ai:generate`.
2. `capability_key` is enabled. Proposed day-one keys (`OQ-AI-02` `Open`): `AI_IMPROVE_HEADLINE`, `AI_IMPROVE_SUMMARY`, `AI_POLISH_EXPERIENCE_BULLETS`, `AI_POLISH_PROJECT_DESCRIPTION`.
3. `AI_TAILOR_RESUME_TO_ROLE` renders in Resume Studio only when that capability is enabled (`OQ-RES-04`).
4. The target row is saved and has source facts of at least 15 characters, matching `422 AI_INSUFFICIENT_SOURCE_FACTS` (`DOC-P5-06` `API-AI-02`).

The button is field-scoped. It names the field: "Improve headline", "Improve bullets". A tone select offers the presets the capability accepts (`CONCISE`, `PROFESSIONAL`, `ENTRY_LEVEL`, `EXECUTIVE`, `ACTION_ORIENTED`). Changing tone does not send a request.

Target domain is explicit in the request body (`PROFILE`, or the portfolio or resume override domain the API defines for that surface). The UI sends `target_entity_type`, `target_entity_id`, `target_field_key`, and `target_parent_id` from the saved row. It does not send email, phone, tokens, or other workspaces' data (`NFR-PRIV-01`).

---

## 3. Request and Progress

```mermaid
sequenceDiagram
    actor User
    participant UI as SCR-AI-02
    participant API as FastAPI AI
    User->>UI: Improve bullets plus tone
    UI->>API: POST ai/suggestions with Idempotency-Key
    API-->>UI: 202 or SSE stages until PENDING_REVIEW
    Note over UI: Saved field stays unchanged
    UI->>User: Current versus Suggested plus coaching notes
    alt Approve
        User->>API: POST approve with both versions
    else Edit and approve
        User->>API: POST edit-and-approve with edited_payload
    else Reject
        User->>API: POST reject
    end
```

1. The client creates one `Idempotency-Key` per click and reuses it on retry.
2. `execution_mode` follows the API default (`SYNC_WITH_FALLBACK` for short fields). When the response is `202` or the client subscribes to `GET .../suggestions/{id}/events`, the surface shows stage labels only: `REQUESTED`, `FALLBACK_SWITCH`, `VALIDATING`, then `PENDING_REVIEW` or `FAILED`.
3. Raw model tokens are never rendered. The suggested text appears after `AntiFabricationValidator` has passed (`DOC-P5-05` Sec. 1.1).
4. `FALLBACK_SWITCH` copy is "Trying the backup model." It does not name a vendor outage in a way that implies the user's text changed.
5. On `201` or the `PENDING_REVIEW` event, focus moves to the review heading.

Provider name (`OPENAI` or fallback) may appear as secondary metadata ("Generated with the primary model" or "Generated with the backup model"). It is not required for the decision.

---

## 4. Review Surface Layout (`SCR-AI-02`)

At `lg` and wider, the surface is a dialog with two columns. Below `lg`, it is a full-height drawer with the current text first and the suggestion second (`DOC-P6-02` `DiffView`).

| Region | Name | Editable | Saved on Approve |
|---|---|---|---|
| Current | "Current saved text" | No | Already stored. Approve replaces it only through the API. |
| Suggested | "Suggested text" | Only after "Edit suggestion" | Yes, verbatim on Approve, or the edited payload on Edit + Approve |
| Anchors | "Facts that must stay" | No | No. Renders `original_facts.immutable_anchors` (role, organization, dates) so the user can see what the model was allowed to use. |
| Coaching | "Coaching notes, not saved" | No | Never. `coaching_notes.tips` render in a complementary region with `role="note"`. |
| Validation | "Grounding check" | No | No. Shows `validation_report.passed` and, when present, the list of numeric tokens found in the source. |
| Quota | "AI usage" | No | No. Remaining allowance from `GET .../ai/usage` when the payload includes it (`OQ-AI-03`). |

Word-level differences use `--studio-diff-remove` and `--studio-diff-add` plus visually hidden text "Removed:" and "Added:" so color is not the only signal. Highlight lists diff per `highlight_id`. A bullet without a matching id is labeled "New bullet" and cannot be approved if the validation report did not pass. The UI does not invent bullets the payload omitted.

`expires_at` is shown as a date when the API sends it (`OQ-AI-04` stays `Open`; the screen displays the timestamp it receives).

---

## 5. The Three Decisions

All three actions require `ai:decide`. They send `suggestion_version` and, for the two apply actions, `target_expected_version` equal to `captured_target_version` from the suggestion (`DOC-P5-05` Sec. 1.3).

| Action | Control | Request | Result in the editor |
|---|---|---|---|
| Approve | Primary button "Approve suggestion" | `POST .../approve` `{ suggestion_version, target_expected_version }` | Target field shows the suggested text. Status "Suggestion approved". |
| Edit + Approve | "Edit suggestion" turns the suggested region into the same control the field uses (plain text or `RichTextEditor`). The primary button becomes "Save and approve". | `POST .../edit-and-approve` with `edited_payload` in the capability's `value_kind` (`PLAIN_TEXT`, `RICH_TEXT_AST`, or `HIGHLIGHT_LIST`) | Target field shows the edited text. Status "Your edited version was saved". |
| Reject | "Reject suggestion" plus optional reason (`PREFER_ORIGINAL_VOICE` and any other enum the API lists) | `POST .../reject` | Target field is byte-for-byte the current saved text. Status "Suggestion rejected. Your text is unchanged." |

Confirm copy before Approve and Save and approve names the field ("Replace the saved headline for this profile"). Reject does not need a second confirm. It is reversible only by typing the suggestion back by hand; the UI says that.

Closing the dialog with Escape or the close button leaves the suggestion in `PENDING_REVIEW` when the user has not chosen a decision. If they had started an edit, the close path asks "Discard your edits to this suggestion?" and still does not call approve or reject until they choose. Saved profile text stays unchanged (`UJ-03` navigate-away path).

A second "Improve" on the same field while one suggestion is `PENDING_REVIEW` warns that the new request will supersede the waiting suggestion (`SUPERSEDED` in `DOC-P2-04` Sec. 5.2). The user confirms before the new `POST`.

---

## 6. Failure, Quota, and Conflict States

| Condition | UI | Data effect |
|---|---|---|
| Fewer than 15 characters of source facts | Inline help and a disabled improve button. Optional link "Add a factual note" focuses the field. | No `POST`. |
| `422 AI_FABRICATION_BLOCKED` | Alert: "The draft suggestion was blocked because it added facts that are not in your text." No suggested prose is shown. | Status `FAILED`. Target unchanged. |
| `422 AI_INSUFFICIENT_SOURCE_FACTS` | Same as the thin-input state, using the API title. | Target unchanged. |
| Provider timeout or `FAILED` | Alert with retry. The `Idempotency-Key` is reused only when the API returned a replayable body; otherwise a new key is used after the user clicks Retry. | Target unchanged. |
| Quota or entitlement denial | The usage region explains the capability is unavailable and links to `SCR-BIL-01`. Numeric caps render only if `GET .../ai/usage` included them (`OQ-AI-03`). | No overwrite. |
| `409` on approve | "This field changed while you were reviewing. Reload the current text, then decide again." The suggestion stays open. The client refetches the target and the suggestion. | No overwrite on the stale version. |
| `403` missing `ai:decide` | Decisions hidden. The user can still read the suggestion if `profile:read` allows the GET. | No apply. |
| Rate limit `429` | Button disabled until the `RateLimit` window. Typed edits in the suggestion stay in the dialog. | No duplicate apply, because the idempotency key is unchanged. |

Coaching tips that mention a metric the user might add ("If you measured the exact reduction, add that number yourself") never appear inside the suggested text region and never ride along in `edited_payload`.

---

## 7. Inbox (`SCR-AI-03`)

`GET .../ai/suggestions` with a status filter defaulting to `PENDING_REVIEW`. Each row shows capability, target field label, created time, and expiry. Opening a row routes to the owning editor with `SCR-AI-02` focused on that suggestion id.

Terminal rows (`APPROVED`, `EDITED_AND_APPROVED`, `REJECTED`, `FAILED`, `SUPERSEDED`, `EXPIRED`) are available under a "History" filter for the caller with `profile:read`. History does not offer Approve again.

`GET .../ai/usage` and `GET .../ai/usage/ledger` render a simple usage summary for workspace readers. Ledger rows show capability, outcome, and time. They do not show prompt text that would repeat another workspace's data; the UI renders only fields the API returns for that caller.

---

## 8. Interaction with Publish, Portfolio, and Resume

1. Publish checklist (`SCR-PUB-01`) lists `PENDING_REVIEW` suggestions that target the portfolio's included fields and links each one to `SCR-AI-02`. The Publish button stays available only when the user has no unresolved suggestions in that checklist, and the server remains the authority if the UI is stale (`API-AI-01`: publish never includes `PENDING_REVIEW` text).
2. Portfolio and resume copy overrides use the same review surface. The heading states the scope: "This suggestion updates the portfolio override" or "This suggestion updates the resume override" or "This suggestion updates the profile". Approve on an override does not call promote-to-canonical (`OQ-PROF-03`, `DOC-P6-05`).
3. Job-description tailoring, when enabled, adds a paste field labeled "Target role description (used only for this suggestion)". The pasted text is untrusted input in the request and is not stored as a profile fact. Suggestions come back through `SCR-AI-02` with the same three decisions. Missing-skill notes render in coaching notes, not as new `profile_skills` rows.

---

## 9. Keyboard and Live Regions

- The dialog's heading is "Review suggestion for {field label}".
- Tab order: current text, suggested text, coaching note, grounding check, Reject, Edit suggestion, Approve.
- Approve and Save and approve are not the default Enter action while focus is in the editor, so a newline cannot approve.
- Live regions announce "Suggestion ready for review", "Suggestion approved", "Suggestion rejected. Your text is unchanged.", and "Suggestion blocked".
- `prefers-reduced-motion` disables the diff highlight transition. The highlight colors and the Removed/Added text remain.
