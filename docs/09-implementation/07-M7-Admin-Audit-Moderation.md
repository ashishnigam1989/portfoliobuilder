# M7 Admin, Audit Read, and Moderation

**Document ID:** `DOC-P9-07`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M7` Admin, audit read, and moderation  
**Stories:** `STY-M7-01` through `STY-M7-04`  
**Migration:** `0008_m7_admin_audit_moderation` (`expand`)  
**Last Updated:** 2026-12-21

This note records the seventh Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

A public abuse report accepts a URL, a reason category, and optional notes. When the URL matches a live path, subdomain, or custom host, the request stores an `OPEN` moderation case. The response is the same when the URL does not match a published address.

A platform admin with a fresh step-up, `X-Admin-Ticket-Id`, and `X-Admin-Reason-Code` can suspend that case. The portfolio visibility becomes `SUSPENDED_MODERATION` in the same request. The next public resolve, on the path and on the subdomain, is not found. The action writes an audit row with the actor and the ticket. A wrong `If-Match` does not suspend the URL. Moderation stays manual: there is no scanner and no automatic takedown.

An admin can add a reserved handle. A later slug claim for that handle is refused. System-locked handles cannot be deleted. Deprecating a template changes catalog status only. The published snapshot keeps its `template_version_id`.

Support diagnostics require step-up and the staff headers. A workspace owner receives `403`. The read runs in a read-only transaction and returns publishing status, domain status, AI usage totals, and an audit count. It does not return credentials or DNS challenge secrets. The inspection itself is recorded in the audit log before that read.

Workspace members with `audit:read_workspace` can page their own audit trail with a signed keyset cursor. Another workspace id returns `404`.

A daily retention hook is registered and returns without archiving or deleting rows. Archive compaction stays future.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-OPS-03` | Manual moderation only. No automated abuse scanner. |
| `OQ-TPL-04` | Deprecation does not move an existing `PublishedVersion` pin. |
| `OQ-OPS-02` | The retention cron is a no-op hook. It does not choose a hot-window or archive SLA. |
| `OQ-PUB-04` | Diagnostics list stored custom-domain status. DNS attempt history stays with self-serve domains. |
| `OQ-TECH-05` | Owner notification is not sent through a new email vendor. |

## Next milestone

`M8` Billing checkout and webhooks stays unstarted while `OQ-BILL-01` and `OQ-BILL-02` are `Open`. Do not start it in this pull request. The organization audit route stays with `M11`.
