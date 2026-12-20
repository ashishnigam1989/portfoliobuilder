# M4 Publish Mode A and Mode B

**Document ID:** `DOC-P9-04`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M4` Publish Mode A and Mode B  
**Stories:** `STY-M4-01` through `STY-M4-05`  
**Migration:** `0005_m4_publish_mode_ab` (`expand`)  
**Last Updated:** 2026-12-20

This note records the fourth Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

A workspace owner with a verified email can claim a public address, publish an immutable `PublishedVersion`, and open that snapshot on a path URL and a platform subdomain. A later profile edit does not change `GET /api/v1/public/portfolios/resolve` until republish. Unpublish returns the public URL to a generic not-available page. Rollback inserts a new version whose payload is the selected earlier snapshot.

Reserved handles from the Phase 4 seed cannot be claimed. Renaming an address leaves a `COOLDOWN_REDIRECT` row, and resolve returns a `308` target for the previous slug. The cooldown length is configuration (`SLUG_COOLDOWN_DAYS`) and the studio does not promise a duration.

`invalidate_edge_caches` is registered and enqueued only after the snapshot commits. If the enqueue fails, the snapshot remains and a `publishing_cache_outbox` row stays `PENDING`.

`custom_domains` exists. A `PENDING_DNS` host resolves as not available, and `GET /internal/v1/domains/tls-allow` returns `403` for that host. No certificate client is called. The custom-domain wizard is absent. Shared-link routes stay unmounted.

The public Next.js page renders the frozen snapshot, including `noindex` when `robots_index` is false. Resolve requests from that page send no cookie.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-PUB-02` | Cooldown is a setting. The UI does not state a length. |
| `OQ-PUB-03` | Resolve reads `PublishedVersion` only. |
| `OQ-PUB-04` | Unverified hosts fail closed. The self-serve wizard is not in this milestone. |
| `OQ-PUB-05` | `shared_access_links` exists. Its routes are not mounted. |
| `OQ-PROD-01` | Public hostnames use `platform_domain` from configuration. |
| `OQ-PROD-02` | Mode C self-serve stays deferred. |
| `OQ-PROD-03` | `robots_index` is per portfolio. There is no directory. |
| `OQ-TPL-04` | The snapshot stores `template_version_id`. Nothing auto-upgrades it. |

## Next milestone

`M5` Resume Studio. Do not start it in this pull request.
