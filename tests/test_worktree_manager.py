import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.task_progress import plan_digest


MANAGER = Path(__file__).resolve().parents[1] / "scripts" / "worktree_manager.py"
BRANCH = "spec/03-02-billing"
PLAN = "03-02"
MANIFEST = ".planning/worktree-release.json"
SUMMARY = ".planning/phases/03-billing/03-02-SUMMARY.md"
EVIDENCE = ".planning/worktree-evidence/03-02.json"


class WorktreeGateTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.tree = Path(temp.name) / "worktree"
        self.root.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("commit", "--allow-empty", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.write(self.root, MANIFEST, json.dumps({"target": "main", "plans": [{
            "id": PLAN, "branch": BRANCH, "base_commit": self.base, "feature": "Submit billing",
            "summary": SUMMARY, "use_cases": ["UC-17"],
        }]}))
        self.commit(self.root, "register scope")
        self.git("worktree", "add", "-b", BRANCH, str(self.tree), self.base)
        self.write(self.tree, SUMMARY, "Plan completed\n")
        self.write(self.tree, "feature.txt", "billing\n")
        self.commit(self.tree, "tested payload")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.root, env=self.env,
                              check=True, capture_output=True, text=True).stdout.strip()

    def gate(self, *args, ok=False):
        result = subprocess.run([sys.executable, str(MANAGER), *args], cwd=self.root,
                                env=self.env, capture_output=True, text=True)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0 if ok else 1, output)
        return output

    def write(self, root, path, content):
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")

    def commit(self, root, message):
        self.git("add", "-A", cwd=root)
        self.git("commit", "-m", message, cwd=root)

    def record(self, *, journeys=None, automated="passed"):
        self.write(self.tree, EVIDENCE, json.dumps({
            "plan_id": PLAN, "tested_commit": self.tested,
            "checks": {"automated": automated, "plan_trace": "passed", "must_haves": "passed",
                       "domain_trace": "passed"},
            "agent_uat": {"UC-17": {"result": "passed", "evidence": "Confirmed request in history"}}
            if journeys is None else journeys,
        }))
        self.commit(self.tree, "verification evidence")

    def register_approved_plan(self, frontmatter, *, require_progress=True):
        self.plan_text = f'---\n{frontmatter}\n---\n<tasks><task type="auto">Implementation</task></tasks>\n'
        self.write(self.root, SUMMARY.replace("-SUMMARY", "-PLAN"), self.plan_text)
        self.commit(self.root, "approve plan")
        self.base = self.git("rev-parse", "HEAD")
        scope = json.loads((self.root / MANIFEST).read_text())
        scope["plans"][0].update(base_commit=self.base, approved_plan_required=require_progress)
        self.write(self.root, MANIFEST, json.dumps(scope))
        self.commit(self.root, "register approved base")
        self.git("reset", "--hard", self.base, cwd=self.tree)
        self.write(self.tree, SUMMARY, "Plan completed\n")
        self.write(self.tree, "feature.txt", "billing\n")
        self.commit(self.tree, "implement approved plan")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)

    def record_review(self, reviewed_head, *, report_head=None, include_progress=True):
        report = f"{PLAN}-TASK-1-REVIEW-1.json"
        directory = Path(SUMMARY).parent
        self.write(self.tree, directory / report, json.dumps({
            "plan": PLAN, "task": 1, "base": self.base, "head": report_head or reviewed_head,
            "reviewer": "Independent test reviewer",
            "spec_compliance": {"verdict": "pass", "evidence": "Use case verified."},
            "code_quality": {"verdict": "pass", "evidence": "Diff reviewed."},
            "findings": [],
        }))
        if include_progress:
            self.write(self.tree, directory / f"{PLAN}-PROGRESS.json", json.dumps({
                "plan": PLAN, "plan_digest": plan_digest(self.plan_text),
                "tasks": {"1": {"status": "complete", "base": self.base, "head": reviewed_head, "report": report}},
            }))
        self.commit(self.tree, "record progress and review")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)
        self.record()

    def test_required_task_review_survives_source_plan_edits_and_rejects_stale_reports(self):
        self.register_approved_plan("task_review: required")
        implementation = self.tested
        self.write(self.tree, SUMMARY.replace("-SUMMARY", "-PLAN"), self.plan_text.replace("required", "off"))
        self.commit(self.tree, "change planning metadata")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)
        self.record()
        self.assertIn("changed the target-approved PLAN", self.gate("merge-check", "--branch", BRANCH))
        self.write(self.tree, SUMMARY.replace("-SUMMARY", "-PLAN"), self.plan_text)
        self.commit(self.tree, "restore approved plan")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)
        self.record()
        self.assertIn("PROGRESS.json", self.gate("merge-check", "--branch", BRANCH))
        self.record_review(implementation, report_head=self.base)
        self.assertIn("Request a fresh review", self.gate("merge-check", "--branch", BRANCH))
        self.record_review(implementation)
        self.gate("merge-check", "--branch", BRANCH, ok=True)
        self.write(self.tree, "feature.txt", "unreviewed later implementation\n")
        self.commit(self.tree, "change reviewed code")
        self.tested = self.git("rev-parse", "HEAD", cwd=self.tree)
        self.record()
        self.assertIn("Unreviewed changes", self.gate("merge-check", "--branch", BRANCH))

    def test_merge_requires_the_approved_dependency_to_be_merged(self):
        self.register_approved_plan("worktree:\n  merge_after: ['03-01']")
        branch = "spec/03-01-schema"
        path = self.tree.with_name("schema")
        summary = str(Path(SUMMARY).with_name("03-01-SUMMARY.md"))
        scope = json.loads((self.root / MANIFEST).read_text())
        scope["plans"].append({"id": "03-01", "branch": branch, "base_commit": self.base, "feature": "Schema",
                               "summary": summary, "use_cases": []})
        self.write(self.root, MANIFEST, json.dumps(scope))
        self.commit(self.root, "register schema")
        self.git("worktree", "add", "-b", branch, str(path), self.base)
        self.write(path, summary, "Completed schema")
        self.write(path, "schema.sql", "SELECT 1;")
        self.commit(path, "implement schema")
        tested = self.git("rev-parse", "HEAD", cwd=path)
        self.write(path, ".planning/worktree-evidence/03-01.json", json.dumps({
            "plan_id": "03-01", "tested_commit": tested,
            "checks": {name: "passed" for name in ("automated", "plan_trace", "must_haves", "domain_trace")},
            "agent_uat": {},
        }))
        self.commit(path, "verify schema")
        self.record()
        self.assertIn("Merge dependency 03-01 before 03-02", self.gate("merge-check", "--branch", BRANCH))
        self.gate("merge", "--branch", branch, ok=True)
        self.gate("merge", "--branch", BRANCH, ok=True)
        self.gate("release-check", ok=True)

    def test_legacy_review_required_plan_can_use_committed_task_reports(self):
        self.register_approved_plan("task_review: required", require_progress=False)
        self.record_review(self.tested, include_progress=False)
        self.gate("merge-check", "--branch", BRANCH, ok=True)

    def test_merge_requires_evidence_with_or_without_checkout(self):
        self.assertIn("Missing committed", self.gate("merge-check", "--branch", BRANCH))
        self.git("worktree", "remove", str(self.tree))
        self.assertIn("Missing committed", self.gate("merge", "--branch", BRANCH))

    def test_releasing_without_checkout_remains_blocked(self):
        self.git("worktree", "remove", str(self.tree))
        output = self.gate("release-check", "--fail-on-unmerged")
        for value in (PLAN, BRANCH, "Submit billing", "UC-17"):
            self.assertIn(value, output)

    def test_old_receipt_cannot_authorize_new_code(self):
        self.record()
        self.write(self.tree, "feature.txt", "untested revision\n")
        self.commit(self.tree, "untested change")
        self.assertIn("Stale or mismatched", self.gate("merge-check", "--branch", BRANCH))

    def test_evidence_commit_cannot_also_change_payload(self):
        self.write(self.tree, "feature.txt", "untested revision\n")
        self.record()
        self.assertIn("must change only", self.gate("merge-check", "--branch", BRANCH))

    def test_uncovered_journey_blocks_merge(self):
        self.record(journeys={})
        self.assertIn("Every declared user journey", self.gate("merge-check", "--branch", BRANCH))

    def test_incomplete_automated_verification_blocks_merge(self):
        self.record(automated="pending")
        self.assertIn("Required verification checks", self.gate("merge-check", "--branch", BRANCH))

    def test_release_rejects_dirty_target(self):
        self.write(self.root, "draft.txt", "local changes\n")
        self.assertIn("Release worktree is not clean", self.gate("release-check"))

    def test_missing_committed_manifest_blocks_release(self):
        self.git("rm", MANIFEST)
        self.git("commit", "-m", "remove manifest")
        self.assertIn(f"Missing committed {MANIFEST}", self.gate("release-check"))

    def test_verified_merge_and_release_without_source_checkout(self):
        self.record()
        self.git("worktree", "remove", str(self.tree))
        self.gate("merge", "--branch", BRANCH, ok=True)
        self.assertIn(self.git("rev-parse", "HEAD"), self.gate("release-check", ok=True))

    def test_unverified_manual_merge_blocks_release(self):
        self.git("merge", "--no-ff", BRANCH)
        self.assertIn("Missing committed", self.gate("release-check"))

    def test_exclusion_requires_exact_scope_approval_and_candidate(self):
        candidate = self.git("rev-parse", "HEAD")
        self.gate("release-check", "--candidate", candidate, "--exclude-plan", PLAN)
        self.gate("release-check", "--candidate", candidate, "--exclude-plan", "wrong", "--approval", "ticket-42")
        self.gate("release-check", "--exclude-plan", PLAN, "--approval", "ticket-42")
        output = self.gate("release-check", "--candidate", candidate, "--exclude-plan", PLAN,
                           "--approval", "ticket-42", ok=True)
        self.assertIn("Approved exclusions: 03-02", output)
        self.git("commit", "--allow-empty", "-m", "new candidate")
        self.assertIn("candidate changed", self.gate("release-check", "--candidate", candidate,
                                                    "--exclude-plan", PLAN, "--approval", "ticket-42"))

    def test_partially_merged_plan_cannot_be_excluded(self):
        self.git("merge", "--no-ff", self.tested)
        self.record()
        candidate = self.git("rev-parse", "HEAD")
        self.assertIn("already contains part", self.gate("release-check", "--candidate", candidate,
                                                         "--exclude-plan", PLAN, "--approval", "ticket-42"))

    def test_unregistered_local_spec_branch_blocks_release(self):
        self.git("branch", "spec/unregistered", BRANCH)
        self.assertIn("Unregistered unmerged worktree branch: spec/unregistered", self.gate("release-check"))

    def test_missing_local_ref_is_not_an_approved_exclusion(self):
        self.git("worktree", "remove", str(self.tree))
        self.git("branch", "-D", BRANCH)
        self.assertIn("Local branch not found", self.gate("release-check"))


if __name__ == "__main__":
    unittest.main()
