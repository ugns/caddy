#!/usr/bin/env bash
set -euo pipefail

builder=$(awk '$1=="FROM" && $NF=="builder" {print $2}' Containerfile)
runtime=$(awk '$1=="FROM" && NF==2 {print $2}' Containerfile)
l4=$(sed -n 's/^ARG LAYER4_VERSION=//p' Containerfile)
oidc=$(sed -n 's/^ARG OIDC_VERSION=//p' Containerfile)
[[ $builder =~ ^docker\.io/library/caddy:([0-9]+\.[0-9]+\.[0-9]+)-builder-alpine@sha256:[a-f0-9]{64}$ ]]
version=v${BASH_REMATCH[1]}
[[ $runtime =~ ^docker\.io/library/caddy:([0-9]+\.[0-9]+\.[0-9]+)-alpine@sha256:[a-f0-9]{64}$ ]]
[[ v${BASH_REMATCH[1]} == "$version" ]]
[[ $l4 =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ $oidc =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]

image=localhost/caddy:ci
podman pull "$builder"
podman pull "$runtime"
podman run --rm --entrypoint sh "$builder" -ec 'test "$CADDY_VERSION" = "$1"' sh "$version"
podman run --rm --entrypoint sh "$runtime" -ec 'test "$CADDY_VERSION" = "$1"' sh "$version"
podman build --format oci --build-arg IMAGE_VERSION="${IMAGE_VERSION:-development}" --build-arg VCS_REF="${VCS_REF:-unknown}" -t "$image" .
[[ $(podman image inspect --format '{{.Architecture}}' "$image") == "${TEST_ARCH:?}" ]]
for ref in "$runtime" "$image"; do
    [[ $(podman run --rm "$ref" caddy version | awk '{print $1}') == "$version" ]]
done

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
podman image inspect "$runtime" > "$tmp/upstream.json"
podman image inspect "$image" > "$tmp/custom.json"
python3 - "$tmp" <<'PY'
import json
import pathlib
import sys
root = pathlib.Path(sys.argv[1])
a, b = [json.loads((root / f"{n}.json").read_text())[0] for n in ("upstream", "custom")]
for key in ("Architecture", "Os"):
    assert a.get(key) == b.get(key), key
for key in ("User", "Entrypoint", "Cmd", "Env", "WorkingDir", "Volumes", "ExposedPorts", "StopSignal", "Healthcheck"):
    assert a["Config"].get(key) == b["Config"].get(key), key
PY

podman run --rm "$runtime" caddy list-modules | grep -E '^[a-z][a-z0-9_.-]*$' | sort -u > "$tmp/upstream-modules"
podman run --rm "$image" caddy list-modules | grep -E '^[a-z][a-z0-9_.-]*$' | sort -u > "$tmp/custom-modules"
comm -23 "$tmp/upstream-modules" "$tmp/custom-modules" > "$tmp/missing"
test ! -s "$tmp/missing"
grep -Fx layer4 "$tmp/custom-modules"
grep -Fx layer4.handlers.proxy "$tmp/custom-modules"
grep -Fx layer4.handlers.tls "$tmp/custom-modules"
grep -Fx http.handlers.oidc "$tmp/custom-modules"
grep -Fx http.oidc.authenticators.cookie "$tmp/custom-modules"
grep -Fx http.oidc.authenticators.bearer "$tmp/custom-modules"

upstream_cap=$(podman run --rm --entrypoint getcap "$runtime" /usr/bin/caddy)
custom_cap=$(podman run --rm --entrypoint getcap "$image" /usr/bin/caddy)
test -n "$upstream_cap"
test "$upstream_cap" = "$custom_cap"
podman run --rm "$image" caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile

# Reject unexpected APK additions, removals, or version changes.
for ref in "$runtime" "$image"; do
    if [[ "$ref" == "$runtime" ]]; then name=upstream; else name=custom; fi
    podman run --rm --entrypoint sh "$ref" -ec 'cat /lib/apk/db/installed' > "$tmp/$name.apk"
done
python3 - "$tmp" <<'PY'
import pathlib
import re
import sys
root = pathlib.Path(sys.argv[1])
def inventory(name):
    result = {}
    for block in (root / (name + ".apk")).read_text().split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
        if "P" in fields and "V" in fields:
            result[fields["P"]] = fields["V"]
    return result
before, after = inventory("upstream"), inventory("custom")
pins = dict(re.findall(r"^    ([a-z0-9_-]+)=([0-9][^\s\\]+)", pathlib.Path("Containerfile").read_text(), re.M))
assert pins, "no remediation pins"
assert before.keys() == after.keys(), (before.keys() - after.keys(), after.keys() - before.keys())
for package in sorted(before):
    expected = pins.get(package, before[package])
    assert after[package] == expected, (package, expected, after[package])
    if before[package] != after[package]:
        print(f"APK {package}: {before[package]} -> {after[package]}")
assert pins.keys() <= before.keys(), "pin is not an inherited package"
PY

# Independently compare the packaged inventory to the actual runtime executable.
cid=$(podman create "$image")
trap 'podman rm -f "$cid" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
podman cp "$cid:/usr/bin/caddy" "$tmp/caddy"
podman cp "$cid:/usr/share/licenses/ugns-caddy" "$tmp/licenses"
podman rm "$cid"
trap 'rm -rf "$tmp"' EXIT
"${GO_BINARY:-go}" version -m "$tmp/caddy" > "$tmp/build-info"
python3 scripts/verify-licenses.py "$tmp/build-info" "$tmp/licenses" "$tmp/custom.apk" "${LICENSE_EVIDENCE_DIR:-$tmp/evidence}" "${TEST_ARCH:?}"
