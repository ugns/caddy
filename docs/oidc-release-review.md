# OIDC release candidate: incremental evidence review

## Scope and evidence

Reviewed PR #20 head [a2c7706](https://github.com/ugns/caddy/commit/a2c7706e2a246b5321f9484979a2f9d1658fcb65), validation build merge commit [6d20a8b](https://github.com/ugns/caddy/commit/6d20a8b95df184737eda1973b0f2aba879d80b4d), and published baseline [v2.11.9-l4.0.1.3-r2](https://github.com/ugns/caddy/releases/tag/v2.11.9-l4.0.1.3-r2). Candidate identity for a future approved release is v2.11.9-l4.0.1.3-oidc.0.4.5-r1; the validation artifact is r0, not a published image.

- [Candidate CI](https://github.com/ugns/caddy/actions/runs/49374427061), [Release](https://github.com/ugns/caddy/actions/runs/49374427480), [Renovate](https://github.com/ugns/caddy/actions/runs/49374427501): passed. Initial ARM64 CI transport failure cleared on rerun without changes.
- [Candidate release bundle](https://github.com/ugns/caddy/actions/runs/49374427480/artifacts/16802391111): review recorded 42/42 file checksums, OCI blob hashes and 506/506 individual license-material hashes passing. Candidate index digest: sha256:516224647741dac0dd88241805b0a5b172a73d4cc1cc726df737f8958a455982.
- [Published baseline workflow](https://github.com/ugns/caddy/actions/runs/48921272615) and [AMD64 artifact](https://github.com/ugns/caddy/actions/runs/48921272615/artifacts/16594046488): review recorded eight artifact checksums passing.

These are historical review records, not proof of integrity or validation for a later build. Recheck final release artifacts. Baseline comparison used AMD64 only; candidate native inventories were reviewed for cross-architecture consistency.

## Dependency and redistribution delta

151 to 160 linked Go modules: nine added, one updated, none removed. Existing Caddy and Layer 4 versions unchanged. Alpine inventory remains 32 packages from 20 origins; package versions and source commits unchanged in the reviewed comparison. The sole existing Go module update is klauspost/compress v1.20.5 to v1.21.0, independently introduced through Renovate.

The following is a historical delta, not a separately maintained dependency catalog. The generated inventories remain authoritative.

| Effective module | Version | Reviewed license | Exact upstream source |
| --- | --- | --- | --- |
| relvacode/caddy-oidc | v0.4.5 | MIT | [018d6c8](https://github.com/relvacode/caddy-oidc/tree/018d6c8666de32b4140c10d6ec28ebc2e92e2625) |
| gorilla/securecookie | v1.1.2 | BSD-3-Clause | [eae3c18](https://github.com/gorilla/securecookie/tree/eae3c1840ec4adda88a4af683ad0f60bb690e7c2) |
| hashicorp/go-cleanhttp | v0.5.2 | MPL-2.0 | [6d9e2ac](https://github.com/hashicorp/go-cleanhttp/tree/6d9e2ac5d828e5f8594b97f88c4bde14a67bb6d2) |
| hashicorp/go-retryablehttp | v0.7.8 | MPL-2.0 | [e1f5485](https://github.com/hashicorp/go-retryablehttp/tree/e1f5485fe84728709b857cb89e17088894c301d6) |
| huandu/go-clone | v1.7.3 | MIT | [a5b2ad7](https://github.com/huandu/go-clone/tree/a5b2ad729df74320d496b19f47f5d0ab37653539) |
| tidwall/gjson | v1.18.0 | MIT | [133f42c](https://github.com/tidwall/gjson/tree/133f42ce2d99d6adb6b5885af6d20939dc4b6fe9) |
| tidwall/match | v1.2.0 | MIT | [afc69bc](https://github.com/tidwall/match/tree/afc69bce52e08c02e78156a7697bd808fc868ec5) |
| tidwall/pretty | v1.2.1 | MIT | [9090695](https://github.com/tidwall/pretty/tree/9090695766b652478676cc3e55bc3187056b1ff0) |
| tidwall/sjson | v1.2.5 | MIT | [b279807](https://github.com/tidwall/sjson/tree/b279807a1bad9fa155988667d97a3d2fff4061b5) |
| klauspost/compress (updated) | v1.21.0 | Existing dependency; see inventory | [b2f84ef](https://github.com/klauspost/compress/tree/b2f84ef9461aa8e944dfe8c6a9d6494a419de451) |

All ten version references resolved to public upstream commits. Preserve license and notice material and provide version-specific source directions with distribution, including both new unmodified MPL-2.0 modules. Apply [redistribution policy](redistribution.md), including continued accessibility and selective source retention if upstream access is insufficient. This is not a legal certification or a new written source offer.

## Vulnerability comparison and residual risk

The reviewed comprehensive reports used different database snapshots (December 11 and 14, 2026). Both reported 15 package-level matches: zero critical, one high, nine medium and five unknown. Reported advisory/package/version identities matched; no added or removed matches were identified. The fixable high/critical enforcement gate passed. This is not a claim that the image is vulnerability-free.

- go-jose/v3 v3.0.5 was present in the published baseline and remains linked; GHSA-mgcc-cww5-fp2q (high), GHSA-4w3g-jfj2-cw2q and GHSA-vvm8-gf78-28g4 remain reported without a fix. GO-2026-6813 also appears. Module-level matching does not establish vulnerable-function reachability. New OIDC execution paths could change exposure even if package findings are unchanged.
- BusyBox CVE-2025-60876 remains inherited; no package change.
- OpenTelemetry GHSA-q7gw-24fr-5p69 and GO-2026-6975 remain reported; evaluate upstream updates through normal maintenance.
- Unknown severity GO-2026-7051, GO-2026-7052, GO-2026-6824 and GO-2026-5932 require exposure review; unknown is not equivalent to low.

Continue comprehensive scans and normal Renovate maintenance. Do not suppress findings or add speculative overrides. Upstream advisory identifiers and security-fix releases are verified; full advisory metadata and additional mitigation guidance remain unavailable. See the dated advisory verification record in [OIDC security acceptance](oidc-security.md). Explicit maintainer acceptance of the remaining advisory uncertainty and residual risks remains outstanding. Function-level reachability has not been established. See [OIDC security acceptance](oidc-security.md) for source findings and deployment blockers.

## Publication boundary

Engineering acceptance and incremental evidence review support consideration of distribution as an opt-in evaluation module. They do not themselves grant approval. Before publication, explicitly dispose of residual risks and remaining advisory uncertainty, validate the actual approved main/tag build, review its fresh evidence, and verify published digest, attestations and anonymous access. Production OIDC remains unapproved pending separate end-to-end security and operational assessment. No application configuration or credentials are bundled.
