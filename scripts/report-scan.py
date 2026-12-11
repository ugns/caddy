#!/usr/bin/env python3
"""Validate and summarize Grype reports without hiding scanner failures."""
import argparse
import json
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--all", action="store_true", help="show every severity")
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    matches = report["matches"]
    if not isinstance(matches, list) or not report.get("descriptor", {}).get("version"):
        raise SystemExit("Invalid Grype report: missing matches or scanner version")
    counts = Counter()
    rows = set()
    for match in matches:
        vuln, artifact = match["vulnerability"], match["artifact"]
        severity = vuln["severity"]
        fix = vuln.get("fix", {})
        versions = tuple(fix.get("versions", []))
        state = fix.get("state", "unknown")
        counts[(severity, state)] += 1
        if args.all or severity.lower() in {"high", "critical"}:
            rows.add((severity, vuln["id"], artifact.get("type", "unknown"),
                      artifact["name"], artifact["version"], state,
                      ", ".join(versions) or "none"))
    print("Severity | Fix state | Match count")
    for (severity, state), count in sorted(counts.items()):
        print(f"{severity} | {state} | {count}")
    print("Severity | Vulnerability | Ecosystem | Package | Installed | Fix state | Fixed versions")
    for row in sorted(rows):
        print(" | ".join(row))
    print(f"Total matches: {len(matches)}")


if __name__ == "__main__":
    main()
