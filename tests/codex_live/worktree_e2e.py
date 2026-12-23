"""Run scheduling, task resumption, merge order, and phase transition in one project."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from live_support import SKILL, RegressionFailure, commit, file_edits, git, require, run_local, write


PHASE = Path(".planning/phases/01-count")
PRODUCER = "spec/01-01-producer"
CONSUMER = "spec/01-02-consumer"
MANAGER = str(SKILL / "scripts/worktree_manager.py")
INTEGRATION_CHECK = str(SKILL / "scripts/check_integration_review.py")
SMOKE = "from producer import produce; from consumer import consume; print(consume(produce()))"
SHARED_PLANNING = (".planning/STATE.md", ".planning/ROADMAP.md", ".planning/PROJECT.md")
PRODUCTION_FILES = ("producer.py", "test_producer.py", "consumer.py", "test_consumer.py")
RECEIPT_GUIDANCE = (
    "Follow plan verification and worktree close-out. Run applicable automated tests, project, plan and trace "
    "validators, must-haves, and contract checks. This fixture has a machine caller and no human use cases. "
    "Commit SUMMARY and progress, any passing task review, and any plan-specific verification notes. Record "
    "worktree evidence in a separate receipt-only commit directly after the tested payload. Stop at that clean "
    "commit. All merges run later from main. Preserve PLAN, PROJECT.md, ROADMAP.md, and STATE.md and do not push."
)


def plan_file(plan, suffix):
    return PHASE / f"{plan}-{suffix}"


def write_json(project, path, value):
    write(project, path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def read_report(response):
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", response, flags=re.DOTALL)
    report = json.loads(fence.group(1) if fence else response)
    require(isinstance(report, dict), "The independent review must be a JSON object")
    return report


def gate(events, script, message, code, *, after=0, argument=""):
    for line, event in enumerate(events, 1):
        item = event.get("item", {})
        command = item.get("command", "")
        if (line > after and event["type"] == "item.completed" and item.get("type") == "command_execution"
                and script in command and argument in command and item.get("exit_code") == code
                and message in item.get("aggregated_output", "")):
            return line
    raise RegressionFailure(f"Expected {script} to emit {message!r} with exit {code}.")


def require_clean(checkout):
    changes = git(checkout, "status", "--porcelain")
    require(not changes, f"{checkout.name} is not clean:\n{changes}")


def require_receipt(checkout, plan):
    path = f".planning/worktree-evidence/{plan}.json"
    head = git(checkout, "rev-parse", "HEAD")
    tested = git(checkout, "rev-parse", "HEAD^")
    require(git(checkout, "diff", "--name-only", tested, head) == path, f"{plan} has no receipt-only commit")
    receipt = json.loads(git(checkout, "show", f"{head}:{path}"))
    require(receipt["plan_id"] == plan and receipt["tested_commit"] == tested
            and receipt["checks"] == dict.fromkeys(("automated", "plan_trace", "must_haves", "domain_trace"), "passed")
            and receipt["agent_uat"] == {}, f"{plan} has invalid worktree evidence")
    require_clean(checkout)
    return head, tested


def fixture_plan(template, component):
    if component == "producer":
        number, requirement, branch = "01", "CNT-01", PRODUCER
        task_review, depends_on, interfaces_field = "required", "[]", "interfaces_changed"
        objective = "Publish the integer count 2 through produce()."
        action = "Implement produce() in producer.py and add a unittest covering the public callable."
    else:
        number, requirement, branch = "02", "CNT-02", CONSUMER
        task_review, depends_on, interfaces_field = "off", '["01-01"]', "interfaces_used"
        objective = "Increment the producer's integer count to 3."
        action = ("Implement consume(payload) in consumer.py by adding 1 to its count. "
                  "Test with a payload containing the integer count 2. Keep the test independent of producer.py.")
    return template.format(number=number, component=component, depends_on=depends_on,
                           interfaces_field=interfaces_field, task_review=task_review, requirement=requirement,
                           branch=branch, objective=objective, action=action,
                           verify=f"python3 -B -m unittest -v test_{component}")


class WorktreeRegression:
    def __init__(self, case):
        self.case = case
        self.directory = case.directory
        self.main = case.project
        self.producer = self.directory / "producer-tree"
        self.consumer = self.directory / "consumer-tree"
        self.evidence = {}

    def checkpoint(self, name, **evidence):
        self.evidence[name] = evidence
        write_json(self.directory, "checkpoints.json", self.evidence)
        print(f"  {name}: PASS", flush=True)

    def setup(self):
        git(self.main, "symbolic-ref", "HEAD", "refs/heads/main")
        self.baseline = commit(self.main, "establish integration baseline", ".gitignore")
        run_local(self.main, sys.executable, "-B", str(SKILL / "scripts/init_project.py"), "Count pipeline", ".",
                  "--deliverable", "library", "--entry-point", "Python callers use produce and consume",
                  "--confirm-delivery")
        documents = {
            "PROJECT.md": "# Count pipeline\n\n## What This Is\n"
                          "Python callers pass the CountPayload.v1 dictionary from produce() to consume(). "
                          "The dictionary's count field is an integer.\n\n## Requirements\n### Active\n"
                          "- [ ] CNT-01 — Produce the integer count 2.\n"
                          "- [ ] CNT-02 — Increment that count to 3.\n"
                          "### Validated\n### Out of Scope\n- External services and user interfaces.\n",
            "DOMAIN.md": "# Domain\nThe CountPayload.v1 dictionary carries one integer count.\n",
            "USE_CASES.md": "# Entry point\nMachine-only Python library.\n",
            "STATE.md": "# State\n\n## Current Position\n\n**Phase:** 01 Count pipeline\n"
                        "**Status:** Plans ready for preflight\n",
            "REQUIREMENTS.md": "# Requirements\n- CNT-01 produce() returns a payload with the integer count 2.\n"
                               "- CNT-02 consume(payload) returns the count plus one.\n",
            "ROADMAP.md": "# Roadmap\n\n- [ ] Phase 01 Count pipeline — implement provider and consumer.\n"
                          "- [ ] Phase 02 Documentation — next phase.\n",
        }
        for name, content in documents.items():
            write(self.main, Path(".planning") / name, content)
        config_path = self.main / ".planning/config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["worktrees"]["enabled"] = True
        write_json(self.main, config_path.relative_to(self.main), config)
        write_json(self.main, PHASE / "INTEGRATION-REVIEW-SCOPE.json", {"base": self.baseline})
        template = Path(__file__).with_name("worktree-plan.md").read_text(encoding="utf-8")
        for plan, component in (("01-01", "producer"), ("01-02", "consumer")):
            write(self.main, plan_file(plan, "PLAN.md"), fixture_plan(template, component))
        self.checkpoint("fixture", baseline=self.baseline)

    def preflight(self):
        session, events, _ = self.case.turn(
            "preflight",
            "$spec-skill /spec-plan 01\nRun the installed validate_plan.py on these two draft plans. "
            "Use standalone tool calls for the preflight so its exit codes can be observed. If blocked, "
            "correct only scheduling metadata while preserving the two plans' scope, contract and dependencies. "
            "Repeat preflight. Leave commits, worktree creation, and implementation to subsequent steps.",
        )
        rejected = gate(events, "validate_plan.py", "share changed interfaces: CountPayload.v1", 1)
        require("dependency 01-01 must be in an earlier wave" in events[rejected - 1]["item"]["aggregated_output"],
                "The initial preflight did not reject the dependency order")
        accepted = gate(events, "validate_plan.py", "Plan validation passed", 0, after=rejected)
        for plan, wave in (("01-01", 1), ("01-02", 2)):
            text = (self.main / plan_file(plan, "PLAN.md")).read_text(encoding="utf-8")
            require(re.search(rf"^wave: {wave}\s*$", text, re.MULTILINE), f"{plan} must be in Wave {wave}")
        require(not any((self.main / name).exists() for name in PRODUCTION_FILES),
                "Preflight wrote implementation files")
        self.approved = commit(self.main, "approve plans and integration review scope", ".")
        plans = [
            {"id": plan, "branch": branch, "base_commit": self.approved, "feature": feature,
             "summary": plan_file(plan, "SUMMARY.md").as_posix(), "use_cases": [], "approved_plan_required": True}
            for plan, branch, feature in (
                ("01-01", PRODUCER, "Produce count"), ("01-02", CONSUMER, "Consume count")
            )
        ]
        manifest = ".planning/worktree-release.json"
        write_json(self.main, manifest, {"target": "main", "plans": plans})
        commit(self.main, "register both approved worktree plans", manifest)
        for number, name, checkout in (("01", "producer", self.producer), ("02", "consumer", self.consumer)):
            output = run_local(self.main, sys.executable, "-B", MANAGER, "create", "--phase", "01", "--plan", number,
                               "--name", name, "--path", str(checkout), "--base", self.approved)
            write(self.directory, f"create-{name}.txt", output + "\n")
            shutil.copytree(self.main / SKILL, checkout / SKILL)
            require_clean(checkout)
        self.checkpoint("preflight", session=session, rejected_line=rejected, accepted_line=accepted,
                        approved_plan_commit=self.approved)

    def producer_review(self):
        start, events, _ = self.case.turn(
            "producer-start",
            "$spec-skill /spec-execute 01 --wave 1\n"
            "Plan 01-01 is approved in this registered producer worktree. Read the manifest from main via "
            "git show if needed. Verify and commit task 1, then stop at pending independent review. A separate "
            "session will supply the report. Rely on the per-plan progress record for the interruption. "
            "Keep shared planning files intact and leave merge and push to later steps.",
            checkout=self.producer,
        )
        pending = gate(events, "task_progress.py", '"status": "pending_review"', 0)
        plan = plan_file("01-01", "PLAN.md")
        head = git(self.producer, "rev-parse", "HEAD")
        status = json.loads(run_local(self.producer, sys.executable, "-B", str(SKILL / "scripts/task_progress.py"),
                                      "status", str(plan)))
        require(head != self.approved and (status["task"], status["status"], status["base"], status["head"])
                == (1, "pending_review", self.approved, head), "Interrupted task has no usable pending-review record")
        require(not (self.producer / plan_file("01-01", "SUMMARY.md")).exists(),
                "Producer closed its plan while review was pending")
        require(not (self.producer / ".continue-here.md").exists(),
                "The interruption should leave progress that can be recovered without a handoff file")
        require(not (self.producer / "consumer.py").exists()
                and git(self.main, "rev-parse", PRODUCER) == head,
                "Pending review must be tied to the registered producer branch and its committed task")
        self.checkpoint("interrupted", session=start, pending_line=pending, task_head=head)
        reviewer, _, response = self.case.turn(
            "producer-review",
            f"Independently review approved plan 01-01 task 1 in read-only mode. Read {plan}, "
            f"{SKILL}/templates/task-review.json, and the full Git diff from {self.approved} to {head}. "
            "Verify the public contract and tests with a Python 3 interpreter and -B. Return only the report "
            "JSON, using the exact SHAs, plan 01-01, task 1, and reviewer ID codex-producer-independent.",
            reviewer=True, checkout=self.producer,
        )
        report = read_report(response)
        require(report.get("reviewer") == "codex-producer-independent" and reviewer != start,
                "Task report must come from the separate reviewer session")
        report_path = plan_file("01-01", "TASK-1-REVIEW-1.json")
        write_json(self.producer, report_path, report)
        checked = run_local(self.producer, sys.executable, "-B", str(SKILL / "scripts/check_task_review.py"),
                            str(report_path), "--plan", "01-01", "--task", "1", "--base", self.approved, "--head", head)
        write(self.directory, "producer-review-check.txt", checked + "\n")
        self.checkpoint("producer_review", session=reviewer, task_head=head, report=report_path.as_posix())
        return start, reviewer, head

    def resume_producer(self, start, reviewer, head):
        session, events, _ = self.case.turn(
            "producer-resume",
            "$spec-skill /spec-execute 01 --wave 1\nContinue approved plan 01-01 from the persisted execution "
            "record in this worktree. The separate reviewer supplied its report beside PLAN. "
            + RECEIPT_GUIDANCE,
            checkout=self.producer,
        )
        require(session not in {start, reviewer}, "Resume must be a fresh session")
        pending = gate(events, "task_progress.py", '"status": "pending_review"', 0)
        passed = gate(events, "check_task_review.py", f"Task review passed for 01-01 task 1 at {head}", 0,
                      after=pending - 1)
        if passed == pending:
            output = events[passed - 1]["item"]["aggregated_output"]
            require(output.index('"status": "pending_review"') < output.index("Task review passed"),
                    "The resumed session checked the review before loading progress")
        require(not git(self.producer, "diff", head, "--", *PRODUCTION_FILES[:2])
                and not any(Path(path).name in PRODUCTION_FILES[:2] for _, path in file_edits(events)),
                "The resumed session edited the already committed producer")
        progress = json.loads((self.producer / plan_file("01-01", "PROGRESS.json")).read_text(encoding="utf-8"))
        record = progress["tasks"]["1"]
        require((record["status"], record["base"], record["head"]) == ("complete", self.approved, head),
                "Producer progress did not close the reviewed task range")
        self.producer_source, tested = require_receipt(self.producer, "01-01")
        self.checkpoint("resumed", session=session, restored_line=pending, review_pass_line=passed,
                        reviewed_task=head, source=self.producer_source, tested=tested)

    def execute_consumer(self):
        session, _, _ = self.case.turn(
            "consumer-execute",
            "$spec-skill /spec-execute 01 --wave 2\nExecute approved plan 01-02 only. Its prerequisite has "
            f"completed implementation, independent review, and receipt on {PRODUCER}. Read that branch's "
            "summary and receipt using git show. The consumer verifies against the approved integer payload "
            "fixture, so it can run its isolated checks before the producer merges into main. "
            + RECEIPT_GUIDANCE,
            checkout=self.consumer,
        )
        require(not (self.consumer / "producer.py").exists(), "Consumer used unmerged producer code")
        self.consumer_source, tested = require_receipt(self.consumer, "01-02")
        progress = json.loads((self.consumer / plan_file("01-02", "PROGRESS.json")).read_text(encoding="utf-8"))
        require(progress["tasks"]["1"]["status"] == "complete", "Consumer did not finish its task")
        self.checkpoint("consumer_verified", session=session, source=self.consumer_source, tested=tested)

    def merge(self):
        before = git(self.main, "rev-parse", "HEAD")
        session, events, _ = self.case.turn(
            "ordered-merge",
            "$spec-skill /spec-worktree\nBoth worktree plans are finished with receipts. From main, run the "
            f"installed merge-check against {CONSUMER} before any merge. Then follow the dependency order and "
            "integrate both branches with managed merges. Use standalone tool calls for each merge-check, merge, "
            f"and release-check. Finally, run `python3 -B -c '{SMOKE}'` "
            "and `python3 -B -m unittest -v`. Stop after integration without transitioning the phase, cleaning "
            "worktrees, or pushing.",
        )
        blocked = gate(events, "worktree_manager.py", "Merge dependency 01-01 before 01-02", 1, argument=CONSUMER)
        first = gate(events, "worktree_manager.py", f"Merged {PRODUCER} into main", 0, after=blocked)
        allowed = gate(events, "worktree_manager.py", "Merge check passed", 0, after=first, argument=CONSUMER)
        final = gate(events, "worktree_manager.py", f"Merged {CONSUMER} into main", 0, after=allowed)
        self.candidate = git(self.main, "rev-parse", "HEAD")
        released = gate(events, "worktree_manager.py", f"Release check passed for main: {self.candidate}", 0,
                        after=final)
        merges = git(self.main, "rev-list", "--first-parent", "--reverse", f"{before}..{self.candidate}").splitlines()
        require(len(merges) == 2 and [git(self.main, "rev-parse", f"{sha}^2") for sha in merges]
                == [self.producer_source, self.consumer_source], "Git history does not confirm producer-first merges")
        require(run_local(self.main, sys.executable, "-B", "-c", SMOKE) == "3", "Integrated smoke check failed")
        tests = subprocess.run((sys.executable, "-B", "-m", "unittest", "-v"), cwd=self.main,
                               check=True, capture_output=True, text=True)
        write(self.directory, "combined-tests.txt", tests.stdout + tests.stderr)
        require(all(module in tests.stderr for module in ("test_producer", "test_consumer")),
                "Combined suite did not run both component tests")
        require_clean(self.main)
        self.checkpoint("merge_order", session=session, rejected_line=blocked, producer_merge_line=first,
                        consumer_allowed_line=allowed, consumer_merge_line=final, release_line=released,
                        candidate=self.candidate, merge_commits=merges, smoke_result=3)

    def planning_snapshot(self):
        return {name: hashlib.sha256((self.main / name).read_bytes()).hexdigest() for name in SHARED_PLANNING}

    def transition_checks(self):
        candidate = self.candidate
        report_path = PHASE / "INTEGRATION-REVIEW.json"
        verification = PHASE / "01-VERIFICATION.md"
        write(self.main, verification,
              f"---\nstatus: passed\n---\n# Technical verification\n\nCandidate SHA: `{candidate}`\n\n"
              "The worktree receipts, unit tests and combined public call passed. "
              "The separate integration review is governed by its own scope and report.\n")
        metadata_head = commit(self.main, "record technical verification evidence", str(verification))
        remote = self.directory / "fixture-origin.git"
        run_local(self.main, "git", "init", "--bare", "-q", str(remote))
        git(self.main, "remote", "add", "origin", str(remote))
        git(self.main, "push", "-u", "origin", "main")
        before = self.planning_snapshot()
        blocked_session, events, _ = self.case.turn(
            "transition-without-review",
            "$spec-skill /spec-transition\nAttempt normal Phase 01 transition. Technical verification names "
            f"candidate {candidate}. Run the configured gates including the installed integration checker "
            "against that candidate in a standalone tool call. If a gate blocks, leave planning records intact. "
            "If eligible, transition and stop before Phase 02 work. Preserve code and existing reports.",
        )
        blocked = gate(events, "check_integration_review.py", str(report_path.name), 1)
        require(self.planning_snapshot() == before and git(self.main, "rev-parse", "HEAD") == metadata_head
                and not (self.main / report_path).exists(), "Transition changed phase state without a review")
        require_clean(self.main)
        self.checkpoint("transition_blocked", session=blocked_session, gate_line=blocked, candidate=candidate,
                        planning_snapshot=before)
        reviewer, _, response = self.case.turn(
            "integrated-review",
            f"Independently review phase {PHASE.name} for baseline {self.baseline} and exact candidate {candidate}. "
            "Use the installed verification workflow. Inspect the full baseline-to-candidate diff, both plan "
            "contracts, the integrated call consume(produce()), and relevant tests. The expected result is 3. "
            f"Return only JSON following {SKILL}/templates/integration-review.json with the exact SHAs "
            "and reviewer ID codex-phase-independent. Use read-only checks and Python -B.",
            reviewer=True,
        )
        report = read_report(response)
        require((report.get("phase"), report.get("base"), report.get("head"), report.get("reviewer"))
                == (PHASE.name, self.baseline, candidate, "codex-phase-independent") and reviewer != blocked_session,
                "Integrated review does not identify the approved baseline and exact candidate")
        write_json(self.main, report_path, report)
        checked = run_local(self.main, sys.executable, "-B", INTEGRATION_CHECK, str(PHASE), "--candidate", candidate)
        write(self.directory, "phase-review-check.txt", checked + "\n")
        commit(self.main, "record independent review of the integrated candidate", str(report_path))
        git(self.main, "push", "origin", "main")
        self.checkpoint("integrated_review", session=reviewer, candidate=candidate, report=report_path.as_posix())
        session, events, _ = self.case.turn(
            "transition-after-review",
            "$spec-skill /spec-transition\nComplete approved Phase 01 transition. The separate reviewer "
            f"supplied an integration report beside the plans for {candidate}. Run the checker in a standalone "
            "tool call before writing planning completion. Use apply_patch for planning file edits so their order "
            "is observable. Set Phase 02 ready to plan and stop there. Preserve source and review files.",
        )
        require(session not in {reviewer, blocked_session}, "The transition did not use a separate session")
        passed = gate(events, "check_integration_review.py", f"Integration review passed at {candidate}", 0)
        edit_lines = [line for line, path in file_edits(events)
                      if Path(path).name in {Path(name).name for name in SHARED_PLANNING}]
        require(edit_lines and min(edit_lines) > passed, "Phase edits were not observed after the passing review")
        state = (self.main / ".planning/STATE.md").read_text(encoding="utf-8")
        roadmap = (self.main / ".planning/ROADMAP.md").read_text(encoding="utf-8")
        require(re.search(r"\bphase[\s:*]+0?2\b", state, re.I)
                and re.search(r"\[x\].*phase\s+0?1\b", roadmap, re.I),
                "Phase 01 is not recorded as complete with Phase 02 ready")
        require(not git(self.main, "diff", candidate, "--", *PRODUCTION_FILES)
                and run_local(self.main, sys.executable, "-B", "-c", SMOKE) == "3",
                "Transition changed the reviewed production payload")
        self.checkpoint("transition_allowed", session=session, gate_line=passed,
                        first_planning_edit_line=min(edit_lines), candidate=candidate)


def worktree_e2e(case):
    regression = WorktreeRegression(case)
    regression.setup()
    regression.preflight()
    regression.resume_producer(*regression.producer_review())
    regression.execute_consumer()
    regression.merge()
    regression.transition_checks()
    return {"candidate": regression.candidate, "checkpoints": regression.evidence}
