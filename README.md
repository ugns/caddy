# Caddy with Layer 4

A general-purpose Caddy container image with the [Layer 4 module](https://github.com/mholt/caddy-l4), based on the [official Caddy Alpine images](https://github.com/caddyserver/caddy-docker).

**Status:** Under development. No supported container release is available yet.

## Scope

- Target platforms: linux/amd64 and linux/arm64.
- Distribution: `ghcr.io/ugns/caddy`.
- Build Caddy using the official Alpine builder and xcaddy with an explicitly pinned Caddy and Layer 4 version.
- Inherit the official runtime image and replace only the Caddy executable, apart from descriptive metadata and required license material.
- Preserve the upstream command, entrypoint, user, working directory, ports, volumes, environment and default configuration.

This is an independent downstream image, not an official Caddy distribution. No deployment-specific configuration, credentials, certificates or policies are included.

## Build and validation contract

The build must use independently digest-pinned builder and runtime images with matching Caddy versions. Verify the resolved Go module versions and reject mismatches. Validate the upstream module set and runtime metadata against the pinned official runtime.

Both architectures must pass HTTP reverse proxy, standard Caddyfile, TCP proxy, TLS termination, PROXY protocol v2 (including original client address and payload), persistence, reload and shutdown tests. Layer 4 configuration support must be documented based on tested behavior.

## Release policy

Git tags use `v<Caddy>-l4.<Layer4>-r<N>`; container tags omit the leading v. For example, `2.11.9-l4.0.1.3-r1` is an illustrative tag, not a published release. Reset the positive revision to 1 when either upstream version changes; increment it for packaging or digest-only rebuilds of the same version pair. Never overwrite a released composite tag. Production consumers should pin the published OCI index digest.

Publish only from validated release tags on main history. Build and test both architectures natively, scan runtime OS and Go dependencies, generate per-platform SBOMs, assemble the verified OCI index, and publish provenance and artifact attestations against the actual published digest. Verify anonymous registry access. A mutable latest alias may be added after a successful release and verification; it is not a deployment identity.

## Maintenance

Renovate proposes reviewed dependency updates without automerge. Track builder and runtime version changes together, their digests independently, and Layer 4 separately. CI must enforce consistency even for manual edits. Pin actions by full commit SHA, restrict workflow permissions and never publish from untrusted pull requests. Schedule security scans of published immutable image digests.

## Licensing

Repository material is licensed under Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Upstream software and bundled dependencies retain their respective licenses. Release packaging must preserve applicable notices and license texts.
