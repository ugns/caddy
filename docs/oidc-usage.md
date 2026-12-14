# OIDC evaluation configuration

This example applies only to an image release containing the pinned OIDC module. Historical Layer-4-only releases do not contain it. This is an evaluation example, not production approval. Read [security acceptance and deployment blockers](oidc-security.md) first.

Use a dedicated HTTPS test hostname, separate OAuth client, distinct cookie name and private backend. Configure the provider to accept exactly the callback URI for that hostname, e.g. https://portal.example/oauth2/callback. Replace all example names with operator-controlled values. Never enable OIDC on existing production routes as part of this evaluation.

```caddyfile
{
    oidc {
        issuer {$OIDC_ISSUER}
        client_id {$OIDC_CLIENT_ID}
        client_secret {env.OIDC_CLIENT_SECRET}
        scope openid
        authenticate cookie {
            name __Host-oidc-evaluation
            secret {env.OIDC_COOKIE_SECRET}
            path /
            same_site lax
            redirect_url https://portal.example/oauth2/callback
            id_claim hd
        }
    }
}

portal.example {
    route {
        oidc {
            allow {
                user *
                claim hd internal.example
            }
        }
        reverse_proxy private-backend:8080
    }
}
```

- Supply issuer, client ID, client secret and a cryptographically random 64-character cookie secret through operator-managed runtime configuration. For example, generate the cookie secret using openssl rand -hex 32 into a protected secret store, not CI logs. Do not commit credentials or embed them in images. The module resolves cookie secret placeholders during provisioning; protect autosaved configuration and admin access, environment access and diagnostic output. Do not use TLS verification bypasses.
- Explicitly configure only cookie authentication; default authenticators may include bearer authentication. Do not use an unconditional allow rule. Use id_claim hd, not UserInfo claim hd. The generic matcher accepts arrays, so this example does not guarantee strict scalar claim enforcement; the intended policy remains a deployment gate.
- Keep Secure, HttpOnly and host-only cookies with path / and SameSite=Lax. Omit max_age to use token expiry; explicit max_age may extend sessions beyond token expiry. Do not assume immediate revocation.
- Keep OIDC and reverse_proxy inside the ordered route; callback must be intercepted by OIDC, not the application. Do not expose the backend directly, and do not trust caller-supplied identity headers. Existing application authorization remains independently enforced.
- Prefer direct TLS termination by Caddy. Where an external proxy is required, configure Caddy trusted_proxies for the actual proxy source CIDRs only, prevent direct untrusted access, and ensure the edge overwrites forwarded host/proto and sanitizes forwarded headers. Never trust all private networks merely for convenience. The absolute redirect_url fixes the intended callback origin; ensure the proxy preserves that origin.
- Validate the exact configuration with caddy validate using the intended image and runtime secret inputs before starting. Test a real browser over HTTPS, allowed and denied identities, expired sessions, provider failures, callback and cookie isolation, and rollback. The local HTTP fixture is not a replacement for these checks.

For Google Workspace use the documented Google issuer and verify the provider's signed ID-token hosted-domain claim; an email suffix, login hint or requested hd parameter is not an authorization control. Do not reuse an existing application's OAuth client or cookies. No application-specific authorization policy is included in the image.
