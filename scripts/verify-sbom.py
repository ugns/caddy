#!/usr/bin/env python3
"""Reject an SBOM that misses the pinned compiled Go modules."""
import json
import pathlib
import re
import sys

containerfile = pathlib.Path("Containerfile").read_text()
caddy = re.search(r"caddy:([0-9.]+)-builder-alpine@", containerfile).group(1)
layer4 = re.search(r"^ARG LAYER4_VERSION=v([^\s]+)", containerfile, re.M).group(1)
compress = re.search(r"^ARG COMPRESS_VERSION=v([^\s]+)", containerfile, re.M).group(1)
oidc = re.search(r"^ARG OIDC_VERSION=v([^\s]+)", containerfile, re.M).group(1)
packages = json.loads(pathlib.Path(sys.argv[1]).read_text())["packages"]
for module, version in (("github.com/caddyserver/caddy/v2", caddy),
                        ("github.com/mholt/caddy-l4", layer4),
                        ("github.com/relvacode/caddy-oidc", oidc),
                        ("github.com/klauspost/compress", compress)):
    found = [p for p in packages if p.get("name") == module
             and p.get("versionInfo", "").removeprefix("v") == version]
    if not found:
        raise SystemExit(f"SBOM missing {module}@{version}")
    print(f"PASS SBOM {module}@{version}")
