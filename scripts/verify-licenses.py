#!/usr/bin/env python3
"""Validate shipped license evidence against the binary and APK database."""
import gzip
import hashlib
import json
import os
import re
from pathlib import Path
import sys
import tarfile
from urllib.parse import quote


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def binary_modules(path):
    modules = {}
    current = None
    version = None
    main = None
    for line in path.read_text().splitlines():
        fields = line.strip().split("\t")
        if len(fields) == 1 and ": go" in line:
            version = line.rsplit(": ", 1)[1]
        elif fields[0] in {"dep", "mod"}:
            require(len(fields) >= 3, f"Malformed build info: {line}")
            name, ver = fields[1:3]
            checksum = fields[3] if len(fields) > 3 else ""
            current = None
            if fields[0] == "mod":
                main = (name, ver)
                if ver in {"", "(devel)"}:
                    continue
            require(name not in modules, f"Duplicate module {name}")
            modules[name] = (ver, checksum, name, ver, checksum)
            current = name
        elif fields[0] == "=>":
            require(current is not None and len(fields) >= 3, f"Invalid replacement: {line}")
            old = modules[current]
            modules[current] = (*old[:2], fields[1], fields[2],
                                fields[3] if len(fields) > 3 else "")
            current = None
    require(version and modules and main, "Incomplete binary build information")
    return version, main, modules


def apk_inventory(path):
    packages = []
    for block in path.read_text().split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
        if "P" not in fields:
            continue
        packages.append({"name": fields["P"], "version": fields["V"],
                         "origin": fields.get("o", fields["P"]),
                         "license": fields.get("L", ""),
                         "aports_commit": fields.get("c", ""),
                         "package_architecture": fields.get("A", "")})
    require(bool(packages), "Empty APK inventory")
    return sorted(packages, key=lambda p: p["name"])


def go_module_reference(path, version):
    # Go module paths may be vanity domains, nested modules or semantic
    # import paths; do not guess a Git repository, tag or subdirectory.
    return "https://pkg.go.dev/" + quote(path, safe="/") + "@" + quote(version, safe="")


def source_references(inventory, packages, revision):
    modules = []
    for module in inventory["modules"]:
        path, version = module["effective_path"], module["effective_version"]
        modules.append({
            "module": module["path"],
            "effective_path": path,
            "effective_version": version,
            "effective_sum": module["effective_sum"],
            "module_version_url": go_module_reference(path, version),
        })
    for package in packages:
        commit = package["aports_commit"]
        # The origin is a separate field: main/community/testing is not
        # recorded in the installed APK database. Do not guess its directory.
        package["aports_tree_url"] = (
            "https://gitlab.alpinelinux.org/alpine/aports/-/tree/" + commit
            if re.fullmatch(r"[0-9a-f]{40}", commit) else None
        )
    go_version = inventory["go_version"]
    require(re.fullmatch(r"go[0-9]+\.[0-9]+(?:\.[0-9]+)?", go_version),
            "Unsupported Go toolchain source version")
    valid_revision = bool(re.fullmatch(r"[0-9a-f]{40}", revision))
    if os.environ.get("LICENSE_RELEASE") == "true":
        require(valid_revision, "Missing packaging source commit")
    return {
        "go_modules": modules,
        "go_toolchain_source_url": "https://go.dev/dl/" + go_version + ".src.tar.gz",
        "packaging_revision": revision if valid_revision else None,
        "packaging_source_url": (
            "https://github.com/ugns/caddy/tree/" + revision if valid_revision else None
        ),
    }


def main():
    info, root, apk, out = map(Path, sys.argv[1:5])
    arch = sys.argv[5]
    inventory = json.loads((root / "go-inventory.json").read_text())
    version, main_module, expected = binary_modules(info)
    require(inventory["go_version"] == version, "Go toolchain mismatch")
    require((inventory["main_path"], inventory["main_version"]) == main_module,
            "Main module mismatch")
    actual = {}
    seen = set()
    missing = []

    def validate_files(files):
        for item in files:
            name = item["path"]
            path = root / name
            require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                    f"Unsafe license path: {name}")
            require(name not in seen and path.is_file() and not path.is_symlink(),
                    f"Duplicate or missing license file: {name}")
            require(hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"],
                    f"License digest mismatch: {name}")
            seen.add(name)

    for module in inventory["modules"]:
        name = module["path"]
        require(name not in actual, f"Duplicate inventory module {name}")
        actual[name] = tuple(module[key] for key in
                             ("version", "sum", "effective_path", "effective_version", "effective_sum"))
        validate_files(module["files"])
        require(not module["has_license_material"] or bool(module["files"]),
                f"License coverage claim without material: {name}")
        if not module["has_license_material"]:
            missing.append(f'{module["effective_path"]}@{module["effective_version"]}')
    require(actual == expected, "License inventory differs from linked Go modules")
    validate_files(inventory["toolchain_files"])
    require({"toolchain/LICENSE", "toolchain/PATENTS"} <= seen, "Missing Go toolchain license")
    for name in ("LICENSE", "NOTICE"):
        require((root / name).is_file() and (root / name).stat().st_size > 0,
                f"Missing project {name}")
    shipped = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(shipped == seen | {"LICENSE", "NOTICE", "go-inventory.json"},
            "Unaccounted license material")
    packages = apk_inventory(apk)
    missing_apk = [p["name"] for p in packages if not p["license"].strip()
                   or p["license"].strip().lower() in {"unknown", "none", "noassertion"}]
    missing_source = [p["name"] for p in packages
                      if not re.fullmatch(r"[0-9a-f]{40}", p["aports_commit"])]
    references = source_references(inventory, packages, os.environ.get("VCS_REF", "unknown"))
    result = {"architecture": arch, "go": inventory, "apk_packages": packages,
              "source_references": references,
              "missing_go_license_material": sorted(missing),
              "missing_apk_license_expressions": missing_apk,
              "missing_apk_source_commits": missing_source}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"license-inventory-{arch}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    with (out / f"license-material-{arch}.tar.gz").open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as archive:
                for name in sorted(shipped):
                    path = root / name
                    member = archive.gettarinfo(str(path), arcname=name)
                    member.uid = member.gid = member.mtime = 0
                    member.uname = member.gname = ""
                    member.mode = 0o644
                    with path.open("rb") as source:
                        archive.addfile(member, source)
    print(f"Verified {len(actual)} compiled Go modules, {len(seen)} material files, "
          f"{len(packages)} Alpine packages")
    for name in sorted(set(missing + missing_apk + missing_source)):
        print(f"LICENSE REVIEW REQUIRED: {name}")
    if os.environ.get("LICENSE_RELEASE") == "true":
        require(not missing and not missing_apk and not missing_source, "Unresolved license evidence blocks release")


if __name__ == "__main__":
    main()
