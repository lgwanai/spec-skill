from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.validate_plan import validate_plan


ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check_task_review.py"
TEMPLATE = ROOT / "templates/task-review.json"


class TaskReviewTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)

    def run_command(self, *args):
        return subprocess.run(args, cwd=self.project, capture_output=True, text=True)

    def run_ok(self, *args):
        result = self.run_command(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.strip()

    def commit(self, message, *paths):
        self.run_ok("git", "add", "--", *paths)
        self.run_ok("git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "commit", "--quiet", "-m", message)
        return self.run_ok("git", "rev-parse", "HEAD")

    def check(self, path, base, head):
        return self.run_command(
            sys.executable, "-B", str(CHECKER), str(path),
            "--plan", "01-01", "--task", "1", "--base", base, "--head", head,
        )

    def test_green_tests_do_not_clear_a_missing_denied_path(self):
        self.run_ok("git", "init", "--quiet")
        (self.project / "README.md").write_text(
            "Only an operator may submit a return. A viewer must receive 403.\n", encoding="utf-8",
        )
        base = self.commit("Specify returns access", "README.md")

        implementation = self.project / "returns.py"
        implementation.write_text("def submit_return(role):\n    return 201\n", encoding="utf-8")
        self.commit("Implement return submission", "returns.py")
        tests = self.project / "test_returns.py"
        tests.write_text(
            "from unittest import TestCase\n"
            "from returns import submit_return\n\n"
            "class ReturnTest(TestCase):\n"
            "    def test_operator_can_submit(self):\n"
            "        self.assertEqual(submit_return('operator'), 201)\n",
            encoding="utf-8",
        )
        first_head = self.commit("Test the allowed path", "test_returns.py")
        self.run_ok(sys.executable, "-B", "-m", "unittest")
        diff = self.run_ok("git", "diff", "--name-only", base, first_head)
        self.assertEqual(set(diff.splitlines()), {"returns.py", "test_returns.py"})

        probe = (sys.executable, "-B", "-c",
                 "from returns import submit_return; print(submit_return('viewer'))")
        observed = self.run_ok(*probe)
        self.assertEqual(observed, "201")
        report = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        report.update(plan="01-01", base=base, head=first_head, reviewer="fixture-reviewer")
        report["spec_compliance"] = {
            "verdict": "blocked",
            "evidence": f"Viewer received {observed}. The access rule requires 403.",
        }
        report["code_quality"] = {
            "verdict": "pass", "evidence": "The operator path returns 201 and its test passed.",
        }
        report["findings"][0]["detail"] = "returns.py:2 allows a viewer to submit."
        first_report = self.project / "01-01-TASK-1-REVIEW-1.json"
        first_report.write_text(json.dumps(report), encoding="utf-8")
        blocked = self.check(first_report, base, first_head)
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("spec_compliance: blocked", blocked.stdout)
        self.assertIn("allows a viewer", blocked.stdout)

        with tests.open("a", encoding="utf-8") as test_file:
            test_file.write(
                "\n    def test_viewer_is_denied(self):\n"
                "        self.assertEqual(submit_return('viewer'), 403)\n"
            )
        red = self.run_command(sys.executable, "-B", "-m", "unittest")
        self.assertNotEqual(red.returncode, 0)
        self.assertIn("201 != 403", red.stderr)
        implementation.write_text(
            "def submit_return(role):\n    return 201 if role == 'operator' else 403\n", encoding="utf-8",
        )
        self.run_ok(sys.executable, "-B", "-m", "unittest")
        self.assertEqual(self.run_ok(*probe), "403")
        fixed_head = self.commit("Enforce the denied path", "returns.py", "test_returns.py")

        stale = self.check(first_report, base, fixed_head)
        self.assertEqual(stale.returncode, 1)
        self.assertIn("Request a fresh review", stale.stdout)
        second_report = self.project / "01-01-TASK-1-REVIEW-2.json"
        report["head"] = fixed_head
        report["spec_compliance"] = {
            "verdict": "pass", "evidence": "Operator receives 201 and viewer receives 403.",
        }
        report["code_quality"]["evidence"] = "Tests prove both branches and passed at the fixed commit."
        report["findings"] = []
        second_report.write_text(json.dumps(report), encoding="utf-8")
        self.assertEqual(self.check(second_report, base, fixed_head).returncode, 0)

        for issue in ("missing_quality", "quality_blocked", "open_finding"):
            with self.subTest(issue=issue):
                incomplete = deepcopy(report)
                if issue == "missing_quality":
                    del incomplete["code_quality"]
                elif issue == "quality_blocked":
                    incomplete["code_quality"]["verdict"] = "blocked"
                else:
                    incomplete["findings"] = [{
                        "severity": "blocking", "dimension": "code_quality",
                        "detail": "Unresolved regression.",
                    }]
                second_report.write_text(json.dumps(incomplete), encoding="utf-8")
                self.assertEqual(self.check(second_report, base, fixed_head).returncode, 1)

    def test_plan_review_setting_is_optional_and_validated(self):
        template = (ROOT / "templates/PLAN.md").read_text(encoding="utf-8")
        plan_text = template.split("```markdown\n", 1)[1].split("\n```", 1)[0]
        plan = self.project / "01-01-PLAN.md"
        for setting in ("", "off", "required", "requird", "true"):
            with self.subTest(setting=setting):
                lines = [
                    f"task_review: {setting}" if line.startswith("task_review:") else line
                    for line in plan_text.splitlines()
                    if setting or not line.startswith("task_review:")
                ]
                plan.write_text("\n".join(lines), encoding="utf-8")
                errors = []
                validate_plan(plan, self.project, errors, [])
                self.assertEqual(
                    any("task_review must be" in error for error in errors),
                    setting in ("requird", "true"),
                )


if __name__ == "__main__":
    unittest.main()
