#!/usr/bin/env python3
"""Regression contract: validation workflows must accept PRs to non-main branches."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = (
    ".github/workflows/build-ben-qbank-v3.yml",
    ".github/workflows/phase0-firebase-emulator.yml",
    ".github/workflows/phase0-verification.yml",
    ".github/workflows/workflow-lint.yml",
)


class PullRequestTriggerContractTest(unittest.TestCase):
    def test_validation_workflows_do_not_restrict_pr_base_to_main(self):
        for relative in WORKFLOWS:
            with self.subTest(workflow=relative):
                source = (ROOT / relative).read_text(encoding="utf-8")
                match = re.search(
                    r"(?m)^  pull_request:\\n(?P<body>(?:(?:    |      ).*\\n)*)",
                    source,
                )
                self.assertIsNotNone(match, f"{relative}: pull_request trigger missing")
                body = match.group("body")
                self.assertNotRegex(
                    body,
                    r"(?m)^    branches\\s*:",
                    f"{relative}: pull_request base-branch filter blocks nested PRs",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
