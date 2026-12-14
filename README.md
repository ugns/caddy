# Caddy with Layer 4 and OIDC

A general-purpose Caddy container image with the [Layer 4 module](https://github.com/mholt/caddy-l4) and [caddy-oidc](https://github.com/relvacode/caddy-oidc), based on the [official Caddy Alpine images](https://github.com/caddyserver/caddy-docker).

**Status:** Publicly available. See [releases](https://github.com/ugns/caddy/releases) for versioned images, verified digests, and release evidence.

## Scope

- Target platforms: linux/amd64 and linux/arm64.
- Distribution: `ghcr.io/ugns/caddy`.
- Build Caddy using the official Alpine builder and xcaddy with explicitly pinned Caddy, Layer 4, and OIDC versions.
- Inherit the official runtime image and replace only the Caddy executable, apart from descriptive metadata, required license material and temporary targeted security fixes.
- Preserve the upstream command, entrypoint, user, working directory, ports, volumes, environment and default configuration.

This is an independent downstream image, not an official Caddy distribution. No deployment-specific configuration, credentials, certificates or policies are included.

## Usage

See [Usage and configuration examples](docs/usage.md) for pulling and pinning an image, standard HTTP configuration, native TCP proxying, TLS termination, PROXY protocol v2, persistent storage and configuration reloads.

The image is intended as a general-purpose alternative to the official Caddy image when Layer 4 and OIDC functionality are required. Public images can be pulled without registry authentication. The first successful release is [`2.11.9-l4.0.1.3-r2`](https://github.com/ugns/caddy/releases/tag/v2.11.9-l4.0.1.3-r2).

```sh
docker pull ghcr.io/ugns/caddy:2.11.9-l4.0.1.3-r2
```

For production, use the immutable OCI index reference from the selected release's `image-reference.txt`. No `latest` container tag is currently provided.

## Build and validation contract

The build must use independently digest-pinned builder and runtime images with matching Caddy versions. Verify the resolved Go module versions and reject mismatches. Validate the upstream module set and runtime metadata against the pinned official runtime.

Both architectures must pass the OIDC acceptance suite as well as HTTP reverse proxy, standard Caddyfile, TCP proxy, TLS termination, PROXY protocol v2 (including original client address and payload), persistence, reload and shutdown tests. Layer 4 configuration support must be documented based on tested behavior.

## Release policy

For OIDC-enabled releases, Git tags use `v<Caddy>-l4.<Layer4>-oidc.<OIDC>-r<N>`; container tags omit the leading v. Previously published Layer-4-only tags retain their identities. For example, `2.11.9-l4.0.1.3-r2` identifies packaging revision 2 of this version pair. The r1 attempt uploaded an image but did not complete attestation or release creation; it is not a supported release. Reset the positive revision to 1 when any upstream version changes; increment it for packaging or digest-only rebuilds of the same version pair. Never overwrite a released composite tag. Production consumers should pin the published OCI index digest.

Publish only from validated release tags on main history. Build and test both architectures natively, scan runtime OS and Go dependencies, generate per-platform SBOMs, assemble the verified OCI index, and publish provenance and artifact attestations against the actual published digest. Verify anonymous registry access. A mutable latest alias may be added after a successful release and verification; it is not a deployment identity.

## Maintenance

Renovate proposes reviewed dependency updates without automerge. Track builder and runtime version changes together, their digests independently, and Layer 4 and OIDC separately. CI must enforce consistency even for manual edits. Pin actions by full commit SHA, restrict workflow permissions and never publish from untrusted pull requests. Schedule security scans of published immutable image digests.

## Vulnerability management

Both release and scheduled scans retain two Grype JSON reports per architecture: a comprehensive report covering all detected vulnerabilities (including those without fixes), and an enforcement report that blocks fixable high or critical findings. Scanner execution errors or invalid reports block validation even when the comprehensive scan does not enforce a severity threshold.

Prefer upstream image and module updates. When a fix is available but not yet incorporated upstream, use explicit, reviewed security pins, verify the resolved versions and runtime compatibility, and rebuild and rescan both architectures. Remove temporary overrides when upstream incorporates the fixes. Never dynamically change dependencies based on scan results during a release build.

High or critical findings without available fixes remain visible for exposure assessment and monitoring; they do not automatically block the fixable-vulnerability gate. Review them before approving a release. Lower-severity findings are handled through normal dependency maintenance. Any false-positive exception requires documented evidence and narrow scope. Never suppress findings merely to pass CI.

## Licensing

Repository material is licensed under Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Upstream software and bundled dependencies retain their respective licenses. Release packaging must preserve applicable notices and license texts.

The builder derives the Go license inventory from the linked binary, resolves module replacements, and copies license and attribution files from the existing module cache and Go toolchain. CI independently compares the inventory against the shipped executable, verifies file hashes, and records Alpine package license expressions and origins. Both architectures provide checksummed license inventories and archives of collected material as release evidence.

Missing module-root license material is flagged for review. A release tag is blocked if unresolved Go module license material or APK license expressions are missing. Filename discovery is not license classification or legal compliance certification: review license terms, nested notices, upstream source availability and any corresponding-source obligations (including Alpine packages) before public redistribution. Alpine package metadata is not a substitute for license texts or corresponding source. See [redistribution review and source availability plan](docs/redistribution.md) for the pre-publication requirements.


## OIDC security status

The OIDC module is included for evaluation. Do not enable it for a production authentication boundary until the upstream advisories, claim matching, browser-only authentication and end-to-end failure-mode tests have been reviewed. The image contains no OAuth credentials or authorization policy. For browser-only use, configure only the cookie authenticator explicitly; the module defaults also include bearer authentication. Cookie session expiration is not necessarily equivalent to immediate identity-provider revocation. See [OIDC evaluation configuration](docs/oidc-usage.md) and [security acceptance and release disposition](docs/oidc-security.md). Historical Layer-4-only releases do not contain OIDC.
