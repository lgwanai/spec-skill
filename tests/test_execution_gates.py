import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.validate_plan import validate_schedule


ROOT = Path(__file__).resolve().parents[1]
PHASE = Path(".planning/phases/01-fixture")


class ExecutionGateTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        (self.repo / PHASE).mkdir(parents=True)
        self.run_ok("git", "init", "-b", "main", "-q")
        self.run_ok("git", "config", "user.name", "Test")
        self.run_ok("git", "config", "user.email", "test@example.invalid")
        self.run_ok("git", "commit", "--allow-empty", "-qm", "baseline")

    def command(self, *args):
        return subprocess.run(args, cwd=self.repo, env=self.env, text=True, capture_output=True)

    def run_ok(self, *args):
        result = self.command(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.strip()

    def script(self, name, *args, error=None):
        result = self.command(sys.executable, "-B", str(ROOT / "scripts" / name), *args)
        if error:
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.strip()

    def write(self, path, value):
        (self.repo / path).write_text(value, encoding="utf-8")

    def commit(self, *paths):
        self.run_ok("git", "add", "--", *paths)
        self.run_ok("git", "commit", "-qm", "fixture update")
        return self.run_ok("git", "rev-parse", "HEAD")

    def report(self, path, **identity):
        self.write(path, json.dumps({
            **identity, "reviewer": "Independent test reviewer",
            "spec_compliance": {"verdict": "pass", "evidence": "Checked the public behavior."},
            "code_quality": {"verdict": "pass", "evidence": "Checked the full diff and tests."},
            "findings": [],
        }))

    def test_resume_uses_persisted_head_and_rejects_stale_report(self):
        plan = PHASE / "01-01-PLAN.md"
        self.write(plan, "---\ntask_review: required\n---\n<tasks>\n"
                   '<task type="auto">first</task>\n<task type="checkpoint:decision">checkpoint</task>\n'
                   '<task type="auto">second</task>\n</tasks>\n')
        base = self.commit(str(plan))

        def progress(action, *args, **kwargs):
            value = self.script("task_progress.py", action, str(plan), *args, **kwargs)
            return json.loads(value) if value else None

        progress("start", "1")
        debug = Path(".planning/debug/order.md")
        (self.repo / debug.parent / "resolved").mkdir(parents=True)
        self.write(debug, "# Debug record\n")
        progress("diagnose", "1", "--debug", str(debug))
        self.assertEqual(progress("status")["status"], "investigating")
        (self.repo / debug).rename(self.repo / debug.parent / "resolved" / debug.name)
        self.write("feature.py", "VALUE = 1\n")
        first = self.commit("feature.py")
        progress("ready", "1")
        self.assertEqual(progress("status"), {
            "task": 1, "status": "pending_review", "base": base, "head": first, "current_head": first,
        })
        progress("start", "3", error="Next implementation task is 1")
        old = PHASE / "01-01-TASK-1-REVIEW-1.json"
        self.report(old, plan="01-01", task=1, base=base, head=first)
        self.write("feature.py", "VALUE = 2\n")
        self.assertEqual(progress("status")["status"], "verify_again")
        progress("complete", "1", "--report", str(old), error="Commit task implementation")
        fixed = self.commit("feature.py")
        self.assertEqual(progress("status")["status"], "verify_again")
        progress("ready", "1")
        progress("complete", "1", "--report", str(old), error="Request a fresh review")
        new = PHASE / "01-01-TASK-1-REVIEW-2.json"
        self.report(new, plan="01-01", task=1, base=base, head=fixed)
        progress("complete", "1", "--report", str(new))
        self.assertEqual(progress("status")["task"], 3)

    def test_preflight_distinguishes_conflicts_from_ordered_handoffs(self):
        first = PHASE / "01-01-PLAN.md"
        second = PHASE / "01-02-PLAN.md"
        self.write(first, "---\nwave: 1\ndepends_on: ['01-02']\nfiles_modified: [src/api]\n"
                   "interfaces_changed: [Returns.v1]\n---\n")
        self.write(second, "---\nwave: 1\ndepends_on: ['01-01', '01-99']\nfiles_modified: [src/api/read.py]\n"
                   "interfaces_used: [Returns.v1]\n---\n")

        def preflight():
            errors = []
            validate_schedule([self.repo / first, self.repo / second], self.repo / ".planning", errors)
            return "\n".join(errors)

        errors = preflight()
        for expected in ("Circular", "unknown dependency 01-99", "share write paths", "share changed interfaces"):
            self.assertIn(expected, errors)
        self.write(first, "---\nwave: 1\ndepends_on: []\nfiles_modified: [src/api]\n"
                   "interfaces_changed: [Returns.v1]\n---\n")
        self.write(second, "---\nwave: 1\nfiles_modified: [consumer.py]\ninterfaces_used: [Returns.v1]\n---\n")
        self.assertIn("share changed interfaces", preflight())
        self.assertNotIn("share write paths", preflight())
        self.write(second, "---\nwave: 2\ndepends_on: ['01']\nfiles_modified: [consumer.py]\n"
                   "interfaces_used: [Returns.v1]\n---\n")
        self.assertEqual(preflight(), "")

    def test_integration_finding_blocks_until_the_fixed_candidate_is_reviewed(self):
        base = self.run_ok("git", "rev-parse", "HEAD")
        scope = PHASE / "INTEGRATION-REVIEW-SCOPE.json"
        report = PHASE / "INTEGRATION-REVIEW.json"
        self.write(scope, json.dumps({"base": base}))
        self.write("producer.py", 'def produce():\n    return {"count": "2"}\n')
        self.write("consumer.py", 'def consume(payload):\n    return payload["count"] + 1\n')
        integrated = self.commit(str(scope), "producer.py", "consumer.py")

        self.run_ok(sys.executable, "-B", "-c", 'from producer import produce; assert produce() == {"count": "2"}')
        self.run_ok(sys.executable, "-B", "-c", 'from consumer import consume; assert consume({"count": 2}) == 3')
        connected = "from producer import produce; from consumer import consume; assert consume(produce()) == 3"
        self.assertNotEqual(self.command(sys.executable, "-B", "-c", connected).returncode, 0)
        self.report(report, phase=PHASE.name, base=base, head=integrated)
        blocked = json.loads((self.repo / report).read_text())
        blocked["findings"] = [{"severity": "blocking", "dimension": "spec_compliance",
                                "detail": "producer.produce returns a string that consumer.consume adds to an integer."}]
        self.write(report, json.dumps(blocked))
        script = "check_integration_review.py"
        self.script(script, str(PHASE), error="unresolved findings")

        self.write("consumer.py", 'def consume(payload):\n    return int(payload["count"]) + 1\n')
        repaired = self.commit("consumer.py")
        self.run_ok(sys.executable, "-B", "-c", connected)
        self.script(script, str(PHASE), error="Request a fresh review")
        self.report(report, phase=PHASE.name, base=base, head=repaired)
        self.assertIn(repaired, self.script(script, str(PHASE)))
        self.commit(str(report))
        self.assertIn(repaired, self.script(script, str(PHASE), "--candidate", repaired))
        metadata = str(PHASE / "01-VERIFICATION.md")
        self.run_ok("git", "mv", "producer.py", metadata)
        self.script(script, str(PHASE), "--candidate", repaired, error="producer.py")
        self.run_ok("git", "mv", metadata, "producer.py")
        self.write("consumer.py", 'def consume(payload):\n    return 0\n')
        self.script(script, str(PHASE), "--candidate", repaired, error="Changes after the reviewed candidate")


if __name__ == "__main__":
    unittest.main()
