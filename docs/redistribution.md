# Redistribution review and source availability plan

This document is an engineering policy and review plan, not a legal opinion or certification. Do not publicly release the image before the corresponding-source collection and review steps below are completed.

## Evidence and source identity

The shipped Caddy binary and installed APK database are authoritative for dependency inventory. Go licensing evidence records the effective module version and file hashes. The APK database records each installed package's name, version, origin, declared license, architecture and exact aports build commit. Deduplicate source retrieval by (origin, version, aports commit), not just package name or upstream release.

Review baseline: PR #12 Release run 48882791589, native AMD64 and ARM64 archives. Artifact checksums were independently verified. Both contain 151 linked Go modules, 244 collected license material files and 32 APK packages from 20 origins. Both share the same Go inventory and APK source identities. These counts are observations, not fixed CI expectations.

The Go module-root text review is preliminary: 70 Apache-style, 48 MIT-style, 32 BSD-style and one CC0 license (github.com/zeebo/blake3). Nested notices and license terms still require review; SBOM NOASSERTION is not a license conclusion.

## Alpine review priorities

- GPL-2.0-only: alpine-baselayout, apk-tools, busybox, pax-utils.
- Mixed terms: musl (including musl-utils).
- GPL/LGPL alternatives: libidn2, libunistring.
- MPL-2.0 AND MIT: ca-certificates.
- Permissive/copyleft alternatives: libcap, zstd. Verify the applicable permissive choice rather than assuming all files qualify.
- Other origins: preserve applicable license and notice material as well.

Collect sources for all 20 origins by default, rather than relying on license-expression heuristics to decide which source to retain. Derive the actual origin set from the image each time, not a hardcoded list.

## Implementation sequence

1. Capture the APK build commit directly from the installed database. Verify it is present and valid before tag builds can proceed.
2. Resolve each origin at that exact commit in the official Alpine aports repository. Verify the APKBUILD package version/revision matches the shipped package. Include the recipe, local patches, configuration, install scripts and source archives referenced by it. Use Alpine's abuild fetch/verify mechanism in an isolated build-only environment; review any recipe before executing it and do not pass secrets. Validate declared source checksums and fail closed on missing or mismatched inputs.
3. Collect applicable Alpine license texts and attribution from the exact sources, including package-specific materials, and evaluate LGPL relinking requirements, MPL source availability and mixed-license cases. Review nested Go licensing material and preserve the exact source identities of compiled replacements. No source tooling or source archive needs to enter the runtime image.
4. Produce deterministic checksummed source bundles and a manifest mapping every binary package to its source origin, version, commit and files. Compare native architectures and deduplicate only where source identities and material are identical.
5. Make source archives and license materials available with the corresponding binary releases at no charge, with discoverable source links in the package/release documentation. Ensure required source remains available for as long as the matching binaries are offered; assess retention for applicable license obligations. Review a registry-hosted source artifact if necessary to provide equivalent access alongside GHCR binaries. Do not rely on short-lived CI artifacts or generic upstream links as the only source.
6. Gate first publication on verified source availability, reviewed license obligations and a complete evidence bundle. Reapply the same checks for subsequent releases and dependency updates.

## References

- https://opensource.org/license/GPL-2.0 (section 3)
- https://softwarefreedom.org/resources/2014/SFLC-Guide_to_GPL_Compliance_2d_ed.html
- https://www.mozilla.org/en-US/MPL/2.0/ (section 3)
- https://github.com/alpinelinux/aports

The repository's Apache-2.0 license applies to project material, not to every dependency or the entire image. License text presence, SPDX declarations and green CI do not establish compliance by themselves.
