# OIDC security acceptance and release disposition

## Scope

The published upstream module is pinned and unmodified. The local fixture uses ephemeral RSA keys, loopback HTTP, and manual cookie transport (including Secure cookies). It is not a browser or TLS interoperability test. Both native CI and release builds must pass the acceptance suite against the compiled image. The fixture deliberately returns an internal hd in UserInfo even when the signed ID token has an external or missing claim.

## Evidence and gates

Commit [9065fbd](https://github.com/ugns/caddy/commit/9065fbddc5cd77ab8256051975c293055c76c7b6) passed [CI](https://github.com/ugns/caddy/actions/runs/49371221535), [release validation](https://github.com/ugns/caddy/actions/runs/49371221471) and [Renovate validation](https://github.com/ugns/caddy/actions/runs/49371221446). This is historical evidence, not evidence for a later commit.

| Area | Acceptance scope |
| --- | --- |
| Authentication | Code exchange, state, S256 PKCE, consumed-code replay, cookie-only authentication |
| Tokens | Invalid signature, issuer, audience, expiry, missing token |
| Authorization | ID-token hd selection; missing, external, case, prefix, suffix, number, object and nonmatching array rejection |
| Sessions | Valid access, tampering, expiry with upstream clock skew, cookie attributes and stripping |
| Request handling | Untrusted forwarded headers, unsafe return URI, no-store on login/callback |
| Provider failure | Cold discovery/JWKS and UserInfo immediate 503, token invalid grant; no protected upstream access |
| Configuration | Missing issuer/client ID, invalid secret length, no allow policy |
| Trusted proxies | New acceptance test: distinct loopback peers, only one explicitly trusted, with identical forwarded headers; pending validation on this commit |

The consumed-code replay test relies on provider code consumption; it does not establish independent state replay protection. The trusted-proxy test checks callback URL generation, not end-to-end TLS or the behavior of a real edge proxy.

## Upstream findings and deployment blockers

- [Cookie implementation](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/authenticator/cookie.go): state and PKCE are generated; nonce is not generated or compared. Nonce is optional in the OIDC code flow, but actual provider behavior and replay protections require review. CSRF browser Max-Age=900 does not establish server-side expiration: securecookie MaxAge(0) and no checked timestamp in the payload. UserInfo subject is not explicitly compared with ID-token subject; username comes from UserInfo. These are source findings, not demonstrated exploits.
- [Claim matcher](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/matchers.go): matching arrays are supported, so a matching array member is not strict scalar hd validation. Do not approve a strict scalar Workspace policy without mitigation or explicit risk disposition.
- [Session clock](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/session/session.go): five-second expiration tolerance. Omit max_age to inherit ID-token expiry; explicit max_age replaces rather than caps it. Stateless sessions do not guarantee immediate provider-side revocation.
- [Provider HTTP setup](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/provider_module.go): RetryMax=5, no explicit overall HTTP client Timeout or provider timeout/retry configuration. [Retry library](https://github.com/hashicorp/go-retryablehttp/blob/v0.7.8/client.go) uses 1, 2, 4, 8, 16 second backoff for immediate 503 without Retry-After. Fixture verifies six requests within 45 seconds; stalls and Retry-After can exceed that nominal schedule. Production availability mitigation or explicit risk disposition is still required. Upstream issue search found no matching ticket; creation attempt returned HTTP 403. No upstream ticket was created by that attempt.
- [Security-fix comparison](https://github.com/relvacode/caddy-oidc/compare/v0.4.3...v0.4.5): reviewed return URI validation, trusted forwarded headers and cache-control changes. Original advisory records remain unverified; do not infer identifiers or affected ranges.

Do not deploy OIDC pending disposition of the above, runtime assessment of subject mismatch, state age, matching arrays and nonce/provider behavior, actual HTTPS browser and Google Workspace testing, upstream isolation and rollback. Report potential security defects through the upstream preferred security reporting channel. Do not carry downstream implementation patches as part of this integration.

## Release readiness versus deployment approval

A green PR validates the image build and tested behavior; it is not authorization to publish or deploy. Before approving distribution, review the current commit's native checks, comprehensive vulnerability reports (including unfixable findings), license evidence and redistribution obligations, resolved module versions, SBOMs and OCI assembly. Review upstream advisories and determine whether unresolved findings permit distributing the opt-in module with documented restrictions. Release only from an approved tag on main; verify publication, immutable digest, attestations and anonymous access after release. No production OIDC configuration is bundled. See [OIDC evaluation configuration](oidc-usage.md).
