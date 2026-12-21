# Copyright (c) 2026 Hygon Information Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/pr-unit-tests.yml"


class PrUnitTestsWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        cls.jobs = cls.workflow["jobs"]

    def test_runs_on_pr_updates_for_main_and_release_lines(self):
        trigger = self.workflow["on"]["pull_request_target"]
        self.assertEqual(
            trigger["branches"],
            ["main", "release/**"],
        )
        self.assertEqual(
            set(trigger["types"]),
            {"opened", "synchronize", "reopened", "ready_for_review"},
        )

    def test_only_the_report_job_has_write_permissions(self):
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertEqual(self.jobs["unit-tests"]["permissions"], {"contents": "read"})
        for job_id, job in self.jobs.items():
            if job_id == "report":
                continue
            self.assertNotIn("write", job.get("permissions", {}).values(), job_id)
        self.assertEqual(
            self.jobs["report"]["permissions"],
            {
                "contents": "read",
                "actions": "read",
                "checks": "write",
                "pull-requests": "write",
            },
        )

    def test_unit_tests_run_pr_head_with_read_only_checkout_and_emit_junit(self):
        steps = self.jobs["unit-tests"]["steps"]
        checkouts = [step for step in steps if step.get("uses") == "actions/checkout@v4"]
        self.assertEqual(len(checkouts), 1)
        self.assertEqual(
            checkouts[0]["with"]["ref"],
            "refs/pull/${{ github.event.pull_request.number }}/head",
        )
        self.assertEqual(checkouts[0]["with"]["persist-credentials"], "false")
        runs = [
            (step.get("env", {}), step["run"]) for step in steps
            if "python -m xmlrunner hosted_unit_tests" in step.get("run", "")
        ]
        self.assertEqual(len(runs), 1)
        env, command = runs[0]
        self.assertEqual(env["PYTHONPATH"], "${{ github.workspace }}/tests")
        self.assertIn("mkdir -p reports", command)
        self.assertIn("--output-file reports/junit.xml", command)

        uploads = [step for step in steps if step.get("uses") == "actions/upload-artifact@v4"]
        self.assertEqual(len(uploads), 1)
        self.assertEqual(uploads[0]["if"], "always()")
        self.assertEqual(uploads[0]["with"]["name"], "junit-xml")
        self.assertEqual(uploads[0]["with"]["path"], "reports/junit.xml")
        self.assertEqual(uploads[0]["with"]["if-no-files-found"], "error")

    def test_report_runs_after_failed_tests_without_checking_out_pr_code(self):
        report = self.jobs["report"]
        self.assertEqual(report["needs"], "unit-tests")
        self.assertEqual(report["if"], "always()")
        steps = report["steps"]
        self.assertEqual(
            [step.get("uses") for step in steps],
            [
                "actions/download-artifact@v4",
                "EnricoMi/publish-unit-test-result-action@v2",
            ],
        )
        self.assertFalse(any("checkout" in step.get("uses", "") for step in steps))
        self.assertFalse(any("run" in step for step in steps))

        download = steps[0]["with"]
        self.assertEqual(download["name"], "junit-xml")
        self.assertEqual(download["path"], "reports")
        publish = steps[1]["with"]
        self.assertEqual(publish["files"], "reports/*.xml")
        self.assertEqual(publish["comment_title"], "PR 测试结果")
        self.assertEqual(publish["check_name"], "单元测试结果")

    def test_hosted_aggregator_only_lists_existing_offline_test_modules(self):
        aggregate = ROOT / "tests/hosted_unit_tests.py"
        self.assertFalse(aggregate.name.startswith("test_"))
        spec = importlib.util.spec_from_file_location("hosted_unit_tests_contract", aggregate)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules = module.HOSTED_TEST_MODULES
        self.assertEqual(tuple(sorted(set(modules))), tuple(modules))
        for module in modules:
            self.assertTrue(module.startswith("test_"), module)
            self.assertTrue((ROOT / "tests" / f"{module}.py").is_file(), module)
        self.assertIn("test_pr_unit_tests_workflow", modules)


if __name__ == "__main__":
    unittest.main()
