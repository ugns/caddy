# Redistribution review and source availability plan

This document is an engineering policy and review plan, not a legal opinion or certification. Do not publicly release the image until applicable redistribution obligations and corresponding-source availability have been reviewed.

## Evidence and source identity

The shipped Caddy binary and installed APK database are authoritative for dependency inventory. Go licensing evidence records the effective module version and file hashes. The APK database records each installed package's name, version, origin, declared license, architecture and exact aports build commit. Identify Alpine sources by (origin, version, aports commit), not just package name or upstream release.

Review baseline: PR #12 Release run 48882791589, native AMD64 and ARM64 archives. Artifact checksums were independently verified. Both contain 151 linked Go modules, 244 collected license material files and 32 APK packages from 20 origins. Both share the same Go inventory and APK source identities. These counts are observations, not fixed CI expectations.

The Go module-root text review is preliminary: 70 Apache-style, 48 MIT-style, 32 BSD-style and one CC0 license (github.com/zeebo/blake3). Nested notices and license terms still require review; SBOM NOASSERTION is not a license conclusion.

## Alpine review priorities

- GPL-2.0-only: alpine-baselayout, apk-tools, busybox, pax-utils.
- Mixed terms: musl (including musl-utils).
- GPL/LGPL alternatives: libidn2, libunistring.
- MPL-2.0 AND MIT: ca-certificates.
- Permissive/copyleft alternatives: libcap, zstd. Verify the applicable permissive choice rather than assuming all files qualify.
- Other origins: preserve applicable license and notice material as well.

## Upstream-first source availability

This project does not modify upstream program source. It compiles upstream Caddy, Layer 4 and (in OIDC-enabled releases) caddy-oidc, selects an explicitly pinned unmodified Go module replacement where necessary, and installs Alpine-distributed packages. Our own packaging and build instructions are public.

- The canonical source is the upstream author's distribution for Go modules and the Go toolchain, at the exact effective version or commit.
- For Alpine binaries, the canonical reference is the matching Alpine aports recipe at the recorded build commit, including any Alpine patches, local files, and the upstream source distribution specified by that recipe.
- Preserve applicable license and attribution texts. Source links do not replace those texts.
- Publish version-specific source references alongside the corresponding image release. Resolve and check exact source identities and availability before publication; a generic homepage or link to a moving branch is not sufficient.
- No blanket source mirroring, mandatory archives for every package, embedded source archives, or separate OCI source artifacts are planned.

## Redistribution review

GPLv2 section 3 applies to binary redistribution even without local modifications. A source link alone does not necessarily satisfy its conditions: the FSF's GPLv2 FAQ describes arrangements to maintain equivalent access when using another site. GPLv3 section 6(d) expressly permits third-party hosting with clear directions and continued source availability. MPL section 3.2 requires source availability and directions to obtain it. Evaluate LGPL and mixed-license requirements separately.

Before a public release, confirm a compliant source-access method for covered packages, including Alpine's modifications and build scripts where applicable. If upstream access is insufficient or cannot be maintained, arrange reliable access, retain or publish the necessary corresponding source selectively, or defer distribution. Do not make a written source offer without confirming the ability to honor it and obtaining maintainer approval. Route source availability issues through the repository's issue tracker, without implying that this is a substitute for any applicable license requirement.

The generated per-platform license inventory includes version-specific Go module discovery links (pkg.go.dev), the official Go toolchain source archive, Alpine aports trees at exact build commits, and the packaging repository at the release commit. Use the effective module path and version to follow the module's repository link to the upstream author distribution; Go module discovery pages are not themselves upstream source repositories. For Alpine, locate the recorded origin in the pinned aports tree and follow the APKBUILD source entries, retaining any patches and build files as applicable. The tree link does not assume main, community or testing. These references are generated offline and do not assert source availability or license compliance.

Keep the generated inventory and release evidence; avoid a parallel manually maintained dependency list. Review new dependencies or changes as part of the release process. No source retrieval or mirroring pipeline is required by default.

## Incremental OIDC candidate review

See [OIDC release evidence](oidc-release-review.md) for the historical candidate comparison with the published Layer-4-only r2 release, including newly introduced MPL-2.0 Go modules and exact source references. The existing upstream-first source availability policy applies to those modules as well. Current source accessibility is not a guarantee of continued access; retain the version-specific directions with the release and address any availability failure under the redistribution policy above.

## References

- https://opensource.org/license/GPL-2.0 (section 3)
- https://www.gnu.org/licenses/old-licenses/gpl-2.0-faq.html
- https://opensource.org/license/gpl-3.0 (section 6)
- https://softwarefreedom.org/resources/2014/SFLC-Guide_to_GPL_Compliance_2d_ed.html
- https://www.mozilla.org/en-US/MPL/2.0/ (section 3)
- https://github.com/alpinelinux/aports

The repository's Apache-2.0 license applies to project material, not to every dependency or the entire image. License text presence, SPDX declarations and green CI do not establish compliance by themselves.
