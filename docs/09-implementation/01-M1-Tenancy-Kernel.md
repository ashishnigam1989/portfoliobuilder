# M1 Tenancy Kernel

**Document ID:** `DOC-P9-01`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M1` Tenancy kernel  
**Stories:** `STY-M1-01` through `STY-M1-07`  
**Migration:** `0002_m1_tenancy_kernel` (`expand`)  
**Last Updated:** 2026-12-20

This note records the first Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

Register creates a user, Argon2id credential, personal workspace, owner membership, empty primary profile shell, session, and one `audit_logs` row in a single transaction. A failure while creating the profile shell rolls the transaction back.

Cross-workspace reads return `404 WORKSPACE_NOT_FOUND`. A session with no tenant context sees zero `professional_profiles` rows (`DB-ISO-01`). `pb_app_rw` cannot `UPDATE` or `DELETE` `audit_logs` (`DB-ISO-06`).

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-WS-01` | OAuth routes return `404 PROVIDER_NOT_ENABLED`. The enabled provider list is empty. |
| `OQ-WS-02` | `POST /api/v1/workspaces` returns `403` and writes no row. |
| `OQ-WS-04` | Invitation create and accept return `403` and write no row. They are absent from navigation. |
| `OQ-B2B-04` | `POST /api/v1/organizations` and organization invites return `403` and write no row. |
| `OQ-BILL-01`, `OQ-BILL-02` | `EntitlementServicePort` reads `plan_entitlements`. Seed rows are `UNLIMITED`. No price constant. Checkout is not mounted. |
| `OQ-TECH-05` | Mail uses `EmailDeliveryPort` and the log adapter. |
| `OQ-OPS-02` | Deletion grace days are a setting (`erasure_grace_days`, default 14). |

## Deviation

`professional_profiles.avatar_media_id` has no foreign key in this revision. `media_assets` is an `M2` table. The composite foreign key lands with that table.

## Next milestone

`M2` Canonical profile and media. Do not start it in this pull request.
