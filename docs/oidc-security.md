# OIDC security acceptance and release disposition

## Scope

The published upstream module is pinned and unmodified. The local fixture uses ephemeral RSA keys, loopback HTTP, and manual cookie transport (including Secure cookies). It is not a browser or TLS interoperability test. Both native CI and release builds must pass the acceptance suite against the compiled image. The fixture deliberately returns an internal hd in UserInfo even when the signed ID token has an external or missing claim.

## Evidence and gates

Commit [a2c7706](https://github.com/ugns/caddy/commit/a2c7706e2a246b5321f9484979a2f9d1658fcb65) passed [CI, attempt 2](https://github.com/ugns/caddy/actions/runs/49374427061/attempts/2), [release validation](https://github.com/ugns/caddy/actions/runs/49374427480) and [Renovate validation](https://github.com/ugns/caddy/actions/runs/49374427501). These are historical results for the reviewed candidate, not evidence for later commits. The first ARM64 CI attempt failed on a Go checksum database transport error; the unchanged rerun passed. See [incremental release evidence](oidc-release-review.md).

| Area | Acceptance scope |
| --- | --- |
| Authentication | Code exchange, state, S256 PKCE, consumed-code replay, cookie-only authentication |
| Tokens | Invalid signature, issuer, audience, expiry, missing token |
| Authorization | ID-token hd selection; missing, external, case, prefix, suffix, number, object and nonmatching array rejection |
| Sessions | Valid access, tampering, expiry with upstream clock skew, cookie attributes and stripping |
| Request handling | Untrusted forwarded headers, unsafe return URI, no-store on login/callback |
| Provider failure | Cold discovery/JWKS and UserInfo immediate 503, token invalid grant; no protected upstream access |
| Configuration | Missing issuer/client ID, invalid secret length, no allow policy |
| Trusted proxies | Passed on both architectures: distinct loopback peers, only one explicitly trusted, with identical forwarded headers |

The consumed-code replay test relies on provider code consumption; it does not establish independent state replay protection. The trusted-proxy test checks callback URL generation, not end-to-end TLS or the behavior of a real edge proxy.

## Upstream findings and deployment blockers

- [Cookie implementation](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/authenticator/cookie.go): state and PKCE are generated; nonce is not generated or compared. Nonce is optional in the OIDC code flow, but actual provider behavior and replay protections require review. CSRF browser Max-Age=900 does not establish server-side expiration: securecookie MaxAge(0) and no checked timestamp in the payload. UserInfo subject is not explicitly compared with ID-token subject; username comes from UserInfo. These are source findings, not demonstrated exploits.
- [Claim matcher](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/matchers.go): matching arrays are supported, so a matching array member is not strict scalar hd validation. Do not approve a strict scalar Workspace policy without mitigation or explicit risk disposition.
- [Session clock](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/session/session.go): five-second expiration tolerance. Omit max_age to inherit ID-token expiry; explicit max_age replaces rather than caps it. Stateless sessions do not guarantee immediate provider-side revocation.
- [Provider HTTP setup](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/provider_module.go): RetryMax=5, no explicit overall HTTP client Timeout or provider timeout/retry configuration. [Retry library](https://github.com/hashicorp/go-retryablehttp/blob/v0.7.8/client.go) uses 1, 2, 4, 8, 16 second backoff for immediate 503 without Retry-After. Fixture verifies six requests within 45 seconds; stalls and Retry-After can exceed that nominal schedule. Production availability mitigation or explicit risk disposition is still required. Upstream issue search found no matching ticket; creation attempt returned HTTP 403. No upstream ticket was created by that attempt.
- [Security-fix comparison](https://github.com/relvacode/caddy-oidc/compare/v0.4.3...v0.4.5): reviewed return URI validation, trusted forwarded headers and cache-control changes. The upstream release announcements identify the security fixes; see the advisory verification record below.

Do not deploy OIDC pending disposition of the above, runtime assessment of subject mismatch, state age, matching arrays and nonce/provider behavior, actual HTTPS browser and Google Workspace testing, upstream isolation and rollback. Report potential security defects through the upstream preferred security reporting channel. Do not carry downstream implementation patches as part of this integration.

## Upstream advisory verification (2026-12-14)

| Advisory | Upstream-designated security-fix release | Published |
| --- | --- | --- |
| [GHSA-wp5q-4w83-m633](https://github.com/relvacode/caddy-oidc/security/advisories/GHSA-wp5q-4w83-m633) | [v0.4.4](https://github.com/relvacode/caddy-oidc/releases/tag/v0.4.4) | 2026-11-18 |
| [GHSA-96gc-j5p6-fp6q](https://github.com/relvacode/caddy-oidc/security/advisories/GHSA-96gc-j5p6-fp6q) | [v0.4.5](https://github.com/relvacode/caddy-oidc/releases/tag/v0.4.5) | 2026-11-20 |

Both advisory identifiers and the upstream-designated security-fix releases were verified against the upstream GitHub release records. The latest published release at review was v0.4.5, pinned to upstream tag commit [018d6c8](https://github.com/relvacode/caddy-oidc/commit/018d6c8666de32b4140c10d6ec28ebc2e92e2625). The upstream [comparison](https://github.com/relvacode/caddy-oidc/compare/v0.4.4...v0.4.5) confirms v0.4.5 is ahead of v0.4.4.

Relevant source changes reviewed: [return URI validation](https://github.com/relvacode/caddy-oidc/commit/bd2e4ef954e1b391bfd87d704f7c10b34fc38fb2), [trusted forwarded headers](https://github.com/relvacode/caddy-oidc/commit/de9eec68eb693d22017eb728b86092274055dc45), and [authentication response cache control](https://github.com/relvacode/caddy-oidc/commit/ddc578764a48d8d227c82a4ea73ecb1b650f2ab1). Relevant acceptance assertions passed on both architectures. Final documentation candidate [a1d17ce](https://github.com/ugns/caddy/commit/a1d17ce45cf1c218dded836ccd2d5856ef8ce10f) passed [CI](https://github.com/ugns/caddy/actions/runs/49384663955), [release validation](https://github.com/ugns/caddy/actions/runs/49384662906), and [Renovate](https://github.com/ugns/caddy/actions/runs/49384662925).

The original full advisory records could not be independently retrieved. Complete descriptions, affected-version ranges, CVSS scores, CVE mappings and additional mitigation guidance remain unverified. Do not infer these from the source comparison or claim exhaustive advisory coverage. The upstream release evidence and downstream tests support consideration of opt-in evaluation distribution, conditional on explicit maintainer acceptance of the remaining uncertainty and residual risks. They do not establish production OIDC readiness.

## Release readiness versus deployment approval

A green PR validates the image build and tested behavior; it is not authorization to publish or deploy. Before approving distribution, review the current commit's native checks, comprehensive vulnerability reports (including unfixable findings), license evidence and redistribution obligations, resolved module versions, SBOMs and OCI assembly. Review the advisory verification record above and obtain explicit maintainer disposition of the remaining advisory uncertainty and other residual risks before distributing the opt-in module with documented restrictions. Release only from an approved tag on main; verify publication, immutable digest, attestations and anonymous access after release. No production OIDC configuration is bundled. See [OIDC evaluation configuration](oidc-usage.md).
