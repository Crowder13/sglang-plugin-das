#!/usr/bin/env python3
# Copyright (c) 2026 Hygon Information Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Run the offline unit-test subset listed for GitHub-hosted runners."""
from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path

from xmlrunner import XMLTestRunner

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
MANIFEST = ROOT / "ci/hosted_unit_tests.json"


def load_suite() -> unittest.TestSuite:
    modules = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(TESTS))
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for module in modules:
        suite.addTests(loader.loadTestsFromName(module))
    return suite


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-file",
        type=Path,
        default=Path("reports/junit.xml"),
        help="JUnit XML output path (default: reports/junit.xml)",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    args.output_file.parent.mkdir(parents=True, exist_ok=True)
    with args.output_file.open("wb") as output:
        runner = XMLTestRunner(
            output=output,
            outsuffix="",
            verbosity=2 if args.verbose else 1,
        )
        result = runner.run(load_suite())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
