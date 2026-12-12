#!/usr/bin/env python3
"""Offline unit tests for version-specific source references."""
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

source_references = runpy.run_path(
    str(Path(__file__).with_name("verify-licenses.py")))["source_references"]


class SourceReferencesTest(unittest.TestCase):
    def fixture(self):
        return (
            {"go_version": "go1.27.4", "modules": [
                {"path": "github.com/example/original", "version": "v1.0.0",
                 "effective_path": "example.org/fork/v2",
                 "effective_version": "v2.0.0+incompatible",
                 "effective_sum": "h1:example"},
            ]},
            [{"origin": "busybox", "aports_commit": "a" * 40}],
        )

    def test_effective_version_and_exact_commits(self):
        inventory, packages = self.fixture()
        with patch.dict(os.environ, {"LICENSE_RELEASE": "true"}):
            references = source_references(inventory, packages, "b" * 40)
        self.assertEqual(inventory["modules"][0]["module_version_url"],
                         "https://pkg.go.dev/example.org/fork/v2@v2.0.0%2Bincompatible")
        self.assertEqual(packages[0]["aports_tree_url"],
                         "https://gitlab.alpinelinux.org/alpine/aports/-/tree/" + "a" * 40)
        self.assertEqual(references["go_toolchain_source_url"],
                         "https://go.dev/dl/go1.27.4.src.tar.gz")
        self.assertEqual(references["packaging_source_url"],
                         "https://github.com/ugns/caddy/tree/" + "b" * 40)

    def test_missing_provenance_never_fabricates_link(self):
        inventory, packages = self.fixture()
        packages[0]["aports_commit"] = ""
        with patch.dict(os.environ, {"LICENSE_RELEASE": "false"}):
            references = source_references(inventory, packages, "unknown")
        self.assertIsNone(packages[0]["aports_tree_url"])
        self.assertIsNone(references["packaging_source_url"])

    def test_missing_release_revision_fails(self):
        inventory, packages = self.fixture()
        with patch.dict(os.environ, {"LICENSE_RELEASE": "true"}):
            with self.assertRaises(SystemExit):
                source_references(inventory, packages, "unknown")


if __name__ == "__main__":
    unittest.main()
