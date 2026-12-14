# OIDC security acceptance

The local fixture uses ephemeral RSA keys, loopback HTTP, and manual cookie transport (including Secure cookies). It is not a browser or TLS interoperability test. Never use the fixture configuration in production. Both native CI and release builds must pass the acceptance tests against the compiled image. The fixture deliberately returns an internal `hd` in UserInfo even when the ID token has an external or missing claim, verifying that authorization uses the ID token.

Outstanding production gates: independently read both advisories; test nonce handling (the reviewed flow does not appear to generate or check nonce), server-side state-cookie lifetime and replay, UserInfo subject binding, strict scalar hd handling (the generic matcher accepts arrays), full provider discovery/JWKS failure and malformed configuration tests, trusted-proxy boundary, browser cookie behavior over HTTPS, Google Workspace real-account checks, isolated upstream deployment and rollback. Stateless sessions do not provide immediate provider-side revocation. Do not treat passing fixture tests as production approval.

## Extended review of v0.4.5

The additional gating tests exercise reuse of a consumed authorization code with its original state cookie, UserInfo HTTP failure, and domain case, prefix, suffix, object and nonmatching array boundaries. Replay rejection here relies on the provider consuming codes; it does not establish independent server-side state replay protection.

Production blockers / source findings (not assertions of successful runtime tests):

- [Cookie implementation](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/authenticator/cookie.go): StartLogin generates state and PKCE but no nonce; callback does not compare a nonce. In code flow nonce is optional under OIDC Core, but PKCE/state protections and the actual provider behavior still require review. CSRF cookie has browser Max-Age=900, while securecookie MaxAge(0) disables server-side age enforcement and the payload contains no timestamp checked by the callback. UserInfo subject is not explicitly compared with ID-token subject; the username is extracted from UserInfo. These are deployment review findings, not demonstrated exploits.
- [Claim matcher](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/matchers.go): accepts arrays of strings, so an exact matching array member is not equivalent to a strict scalar hd requirement. The nonmatching-array test does not resolve that limitation. Do not approve the Workspace policy as strict scalar without mitigation or explicit risk review.
- [Session clock](https://github.com/relvacode/caddy-oidc/blob/v0.4.5/session/session.go): five-second expiration tolerance; omit max_age to inherit ID-token expiration. Explicit max_age replaces rather than caps that expiry.
- [Security-fix comparison](https://github.com/relvacode/caddy-oidc/compare/v0.4.3...v0.4.5): reviewed fixes for return URI validation, trusted forwarded headers and authentication response cache control. Direct advisory records remain unverified; do not infer advisory identifiers or affected ranges from the diff alone.

Remaining runtime gates include server-side state age, subject mismatch, matching array, nonce/provider behavior, cold discovery/JWKS failures, trusted-proxy positive case, invalid configuration, and real HTTPS/Google testing. Do not deploy pending disposition of these findings.
