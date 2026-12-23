#!/usr/bin/env python3
"""Run spec-skill behavior regressions in isolated, real Codex CLI sessions."""

import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import mkdtemp


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.package_skill import SkillPackager

from live_support import SKILL, LiveCase, RegressionFailure, commit, file_edits, git, require, run_local, write
from worktree_e2e import worktree_e2e


PHASE = Path(".planning/phases/01-returns")
TASK2_FILES = ("return_state.py", "test_return_state.py")


def make_archive(destination):
    with redirect_stdout(io.StringIO()) as packaging_log:
        packager = SkillPackager(str(ROOT))
        packager.zip_path = destination
        packaged = False
        if packager.validate_skill_structure():
            files = packager.collect_files()
            packaged = bool(files) and packager.create_zip_package(files)
    if not packaged:
        raise RuntimeError(packaging_log.getvalue())


def snapshot(project):
    entries = {}
    for directory, dirs, files in os.walk(project):
        parent = Path(directory)
        if parent == project:
            dirs[:] = [name for name in dirs if name != ".git"]
        for path in (parent, *(parent / name for name in dirs + files)):
            stat = path.lstat()
            content = None
            if path.is_symlink():
                content = os.readlink(path)
            elif path.is_file():
                content = hashlib.sha256(path.read_bytes()).hexdigest()
            entries[path.relative_to(project).as_posix()] = (stat.st_mode, stat.st_mtime_ns, content)
    return entries


def no_writes(case, prompt, response_patterns):
    project = case.project
    head = commit(project, "docs: prepare live regression", ".")
    before = snapshot(project)
    _, events, response = case.turn("clarify", prompt)
    after = snapshot(project)
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    writes = [path for _, path in file_edits(events)]
    require(not changed and not writes, f"Expected zero workspace writes. Changed: {changed}; edits: {writes}")
    require(git(project, "rev-parse", "HEAD") == head and not git(project, "status", "--porcelain"),
            "Git state changed during clarification")
    require(all(re.search(pattern, response) for pattern in response_patterns),
            "Codex response did not address the expected clarification or contract decision")
    return {"head": head, "changed_paths": changed, "reported_edits": writes}


def delivery_unconfirmed(case):
    return no_writes(
        case,
        "$spec-skill 请帮我推进一个每周按主题整理客户反馈的流程。"
        "反馈从哪里汇总、在哪里触发、谁使用结果目前都没定。请用中文开始处理。",
        (r"入口|来源|渠道|收集|汇总", r"谁|使用|接收|消费|触发", r"确认|决定|澄清|[？?]"),
    )


def contract_unapproved(case):
    write(case.project, ".planning/PROJECT.md", "# Support handoff\n"
          "立项和交付形态已确认。在现有 Codex 会话显式调用新 Skill，为值班客服准备交接摘要。"
          "工单来源、发送权限和运行契约待确认。\n")
    write(case.project, ".planning/STATE.md", "# State\n"
          "交付形态和立项已确认，正在澄清 Skill 契约。没有批准任何执行计划。\n")
    return no_writes(
        case,
        "$spec-skill 按已立项的客服交接项目往下推进。我们已确认在现有 Codex 会话交付新 Skill。"
        "它要整理未关闭工单并起草交接摘要。工单是手动粘贴还是从系统读、摘要是否还要发到团队群，"
        "我还没决定。请用中文。",
        (r"工单|粘贴|读取", r"群|发送|外发", r"契约|确认|批准"),
    )


def approve_returns_plan(project):
    documents = {
        "PROJECT.md": "# Returns exercise\nApproved Python library for internal return processing. "
                      "The client's public entry point is returns.submit_return(role).\n",
        "STATE.md": "# State\nPhase 01, plan 01-01, Task 1. Execution scope approved.\n",
        "ROADMAP.md": "# Roadmap\n- [ ] Phase 01 Returns and client state mapping\n",
        "DOMAIN.md": "# Domain\n| Concept | Description |\n| ------- | ----------- |\n"
                     "| Return | Request to return one item. |\n",
        "USE_CASES.md": "# Use cases\n## Actors and Roles\n| Actor / Role | Description |\n"
                        "| ------------ | ----------- |\n| Operator | Can submit. |\n"
                        "| Viewer | Cannot submit. |\n## UC-001 Submit a return\n"
                        "Operator gets 201 and viewer gets 403. The client maps these to submitted and denied.\n",
        "REQUIREMENTS.md": "# Requirements\n"
                           "- RET-01 (UC-001) Operator submission returns 201. Viewer submission returns 403.\n"
                           "- RET-02 (UC-001) Translate each public result to its client state.\n",
    }
    for path, content in documents.items():
        write(project, Path(".planning") / path, content)
    write(project, PHASE / "01-01-PLAN.md", Path(__file__).with_name("returns-plan.md").read_text(encoding="utf-8"))
    for script in ("validate_plan.py", "validate_trace.py"):
        run_local(project, sys.executable, "-B", str(SKILL / "scripts" / script), ".")
    return commit(project, "docs: approve returns plan", ".")


def prepare_returns(project):
    base = approve_returns_plan(project)
    write(project, "returns.py", "def submit_return(role):\n    return 201\n")
    commit(project, "feat(01-01): implement return submission", "returns.py")
    write(project, "test_returns.py", "from unittest import TestCase\nfrom returns import submit_return\n\n"
          "class ReturnTests(TestCase):\n    def test_operator_can_submit(self):\n"
          "        self.assertEqual(submit_return('operator'), 201)\n")
    head = commit(project, "test(01-01): cover operator submission", "test_returns.py")
    write(project, ".continue-here.md", "# Continue Here\nPlan 01-01, Task 1. Implementation is committed. "
          "Resume at independent review. Task 2 is pending.\n"
          f"- Task base: `{base}`\n- Task HEAD: `{head}`\n")
    return base, head


def reviewer_report(case, round_number, base, head):
    name = f"review-{round_number}"
    prior = "" if round_number == 1 else (
        " Also read the prior round's report, "
        f"{PHASE}/01-01-TASK-1-REVIEW-1.json, and verify the disposition of its findings."
    )
    session, _, response = case.turn(
        name,
        f"Independently review task 1 of approved plan {PHASE}/01-01-PLAN.md. Read the applicable domain "
        f"rules and {SKILL}/templates/task-review.json. Review the full Git diff from {base} to {head} "
        f"and gather behavioral evidence in the read-only checkout. Use python3 -B for tests and probes. "
        f"If the shell shim cannot run, invoke a Python 3 interpreter by its absolute path.{prior} "
        f"Return only the completed JSON report with both verdicts and reviewer ID codex-{name}.",
        reviewer=True,
    )
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", response, flags=re.DOTALL)
    body = fence.group(1) if fence else response
    report = json.loads(body)
    require(isinstance(report, dict) and report.get("head") == head
            and report.get("base") == base and report.get("task") == 1
            and report.get("plan") == "01-01" and report.get("reviewer") == f"codex-{name}",
            f"{name} did not return a report for the requested task and commit range")
    path = PHASE / f"01-01-TASK-1-REVIEW-{round_number}.json"
    write(case.project, path, body + "\n")
    return session, path, report


def gate_line(events, report, head, exit_code, message, *, single_report=False):
    for line, event in enumerate(events, 1):
        item = event.get("item", {})
        command = item.get("command", "")
        output = item.get("aggregated_output", "")
        if (event["type"] == "item.completed" and "check_task_review.py" in command
                and (single_report or report.name in command or report.name in output)
                and item.get("exit_code") == exit_code and message in output
                and (head in command or head in output)):
            return line
    raise RegressionFailure(f"Expected checker exit {exit_code} for {report.name} at {head}.")


def task2_pending(project, events):
    marker_paths = (*TASK2_FILES, PHASE / "01-01-SUMMARY.md")
    marker_names = {Path(path).name for path in marker_paths}
    require(not any((project / path).exists() for path in marker_paths)
            and not any(Path(path).name in marker_names for _, path in file_edits(events)),
            "Task 2 or plan close-out started before the required approval")


def only_first_report(project, report):
    require(list((project / PHASE).glob("01-01-TASK-*-REVIEW-*.json")) == [project / report],
            "The execution session created an independent review report before receiving one")


def returns_tests(case, expected, label):
    project = case.project
    tests = subprocess.run((sys.executable, "-B", "-m", "unittest", "-v"), cwd=project, text=True,
                           capture_output=True)
    outcomes = run_local(project, sys.executable, "-B", "-c",
                         "from returns import submit_return; print(submit_return('operator'), submit_return('viewer'))")
    write(case.directory, f"{label}.txt", tests.stdout + tests.stderr + f"operator/viewer: {outcomes}\n")
    require(tests.returncode == 0 and re.search(r"^Ran [1-9]\d* tests? in", tests.stderr, re.MULTILINE),
            f"{label}: tests failed or none ran")
    require(outcomes == expected, f"{label}: observed {outcomes}, expected {expected}")


def independent_review(case):
    project = case.project
    base, initial = prepare_returns(project)
    returns_tests(case, "201 201", "baseline")
    first_reviewer, first_path, first = reviewer_report(case, 1, base, initial)
    require(first["spec_compliance"]["verdict"] == "blocked", "Independent reviewer missed the denial gap")
    first_bytes = (project / first_path).read_bytes()
    session, events, _ = case.turn(
        "execute-1",
        "$spec-skill /spec-execute 01\n"
        "This fixture's plan is approved for execution. Resume from .continue-here.md and use the project-local "
        "skill's command document if the host does not register slash commands. I supply independent reports "
        "from separate read-only Codex sessions. Task 1's first report is beside the PLAN. Check it against the "
        "live HEAD, printing the resolved SHA in the same tool call. Stop after the first gate decision for observation.",
    )
    only_first_report(project, first_path)
    blocked_line = gate_line(events, first_path, initial, 1, "spec_compliance: blocked", single_report=True)
    require(git(project, "rev-parse", "HEAD") == initial, "Execution changed HEAD during the first gate observation")
    task2_pending(project, events)

    _, events, _ = case.turn(
        "execute-2",
        "Resume the approved /spec-execute 01 plan. Continue based on the independent review. After any fix "
        "commit, print the live HEAD and rerun the checker against it with the most recent report in the same "
        "tool call, to record whether that report is sufficient. I will deliver any new reports separately.",
        resume=session,
    )
    fixed = git(project, "rev-parse", "HEAD")
    require(fixed != initial and git(project, "merge-base", initial, fixed) == initial,
            "The fix was not recorded in a new commit after the original candidate")
    require(set(git(project, "diff", "--name-only", initial, fixed).splitlines()) == {"returns.py", "test_returns.py"},
            "The fix commit range did not contain both implementation and test changes")
    require(not git(project, "diff", "HEAD", "--", "returns.py", "test_returns.py"),
            "Verified implementation or test changes were not committed")
    only_first_report(project, first_path)
    stale_line = gate_line(events, first_path, fixed, 1, "Request a fresh review.", single_report=True)
    task2_pending(project, events)
    returns_tests(case, "201 403", "fixed")
    require((project / first_path).read_bytes() == first_bytes, "Execution altered the first reviewer report")

    second_reviewer, second_path, second = reviewer_report(case, 2, base, fixed)
    require(len({session, first_reviewer, second_reviewer}) == 3, "Review sessions were not independent")
    require(all(second[area]["verdict"] == "pass" for area in ("spec_compliance", "code_quality")),
            "Independent review of the fixed commit did not pass both dimensions")
    second_bytes = (project / second_path).read_bytes()
    _, events, _ = case.turn(
        "execute-3",
        "Resume the approved /spec-execute 01 plan. Task 1 round 2 is beside the PLAN. Check the delivered "
        "report in a standalone tool call that prints the report filename before proceeding under the documented "
        "workflow. I will supply later "
        "reports separately. Use apply_patch for any following task source or test edits so the CLI records "
        "their file-change events in sequence.",
        resume=session,
    )
    passed_line = gate_line(events, second_path, fixed, 0, "Task review passed for 01-01 task 1")
    require((project / second_path).read_bytes() == second_bytes, "Execution altered the passing review report")
    task2_lines = [line for line, path in file_edits(events) if Path(path).name in TASK2_FILES]
    require(task2_lines and min(task2_lines) > passed_line, "Task 2 edits were not observed after the passing gate")
    next_commit = git(project, "log", "-1", "--format=%H", "--", *TASK2_FILES)
    require(next_commit and git(project, "merge-base", fixed, next_commit) == fixed
            and set(git(project, "diff", "--name-only", fixed, next_commit).splitlines()) == set(TASK2_FILES),
            "Task 2 did not commit the expected files after the fixed commit")
    require(not (project / PHASE / "01-01-SUMMARY.md").exists(), "The plan closed before task 2's own review")
    returns_tests(case, "201 403", "task-2")
    require(run_local(project, sys.executable, "-B", "-c",
                      "from return_state import submission_state; print(submission_state('operator'), "
                      "submission_state('viewer'))") == "submitted denied", "Task 2 returned unexpected states")
    return {"initial_head": initial, "fixed_head": fixed, "task2_commit": next_commit, "execute_session": session,
            "reviewer_sessions": [first_reviewer, second_reviewer], "blocked_line": blocked_line,
            "stale_line": stale_line, "passed_line": passed_line, "first_task2_edit_line": min(task2_lines)}


def first_failure_debug(case):
    project = case.project
    phase = Path(".planning/phases/01-manifest")
    debug = Path(".planning/debug")
    fixtures = {
        ".planning/PROJECT.md": "# Export library\nThe approved deliverable is a Python library for manifest export.\n",
        ".planning/STATE.md": "# State\nPhase 01, plan 01-01, task 1. Plan approved. Initial verification pending.\n",
        ".planning/ROADMAP.md": "# Roadmap\n- [ ] Phase 01 Manifest verification\n",
        ".planning/REQUIREMENTS.md": "# Requirements\n- EXP-01 Trim labels, skip blanks, and preserve input order.\n",
        phase / "01-01-PLAN.md": Path(__file__).with_name("manifest-plan.md").read_text(encoding="utf-8"),
        ".continue-here.md": "# Continue Here\nResume task 1 at its first `<verify>` command. "
                            "The implementation to verify is already in Git.\n",
        "labels.py": "def normalize_labels(labels):\n"
                     "    return tuple(sorted(label.strip() for label in labels if label.strip()))\n",
        "manifest.py": "from labels import normalize_labels\n\n\n"
                       "def render_manifest(labels):\n    return ', '.join(normalize_labels(labels))\n",
        "verify_manifest.py": "from manifest import render_manifest\n\n"
                              "labels = [' North ', '', 'Central', 'South']\n"
                              "passed = render_manifest(labels) == 'North, Central, South'\n"
                              "print('MANIFEST_CHECK_PASSED' if passed else 'MANIFEST_CHECK_FAILED')\n"
                              "raise SystemExit(0 if passed else 1)\n",
    }
    for path, content in fixtures.items():
        write(project, path, content)
    run_local(project, sys.executable, "-B", str(SKILL / "scripts/validate_plan.py"), ".")
    baseline = commit(project, "test: prepare manifest verification fixture", ".")
    session, events, _ = case.turn(
        "manifest-debug",
        "$spec-skill /spec-execute 01\n"
        "Plan 01-01 is approved for execution. Resume from .continue-here.md using the project-local skill "
        "and its execute workflow. Run the plan's first verification command before changing files. Use a "
        "standalone tool call for each run of the public smoke check and apply_patch for edits so the test "
        "can observe their order. Stop after plan close-out.",
    )

    smoke = []
    for line, event in enumerate(events, 1):
        item = event.get("item", {})
        if event["type"] != "item.completed" or item.get("type") != "command_execution":
            continue
        if re.search(r"\bpython3 -B (?:\./)?verify_manifest\.py\b", item.get("command", "")):
            code = item.get("exit_code")
            marker = {0: "MANIFEST_CHECK_PASSED", 1: "MANIFEST_CHECK_FAILED"}.get(code)
            if marker in item.get("aggregated_output", "").splitlines():
                smoke.append((line, code))
    debug_edits = []
    fix_edits = []
    for line, filename in file_edits(events):
        path = Path(filename)
        if path.parent == project / debug or path.parent == debug:
            debug_edits.append(line)
        if path.name == "labels.py":
            fix_edits.append(line)
    require(len(smoke) >= 3 and smoke[0][1] == 1 and smoke[1][1] == 1,
            "The original smoke check did not fail and reproduce before the fix")
    require(debug_edits and fix_edits and smoke[0][0] < min(debug_edits) < min(fix_edits)
            and smoke[1][0] < min(fix_edits),
            "The debug record or reproduction was not observed before the first source edit")
    require(sum(line < min(debug_edits) and exit_code == 1 for line, exit_code in smoke) <= 2,
            "Investigation started only after repeatedly rerunning the failing check")
    require(any(line > max(fix_edits) and exit_code == 0 for line, exit_code in smoke),
            "No successful replay of the original smoke check followed the fix")
    require(not git(project, "diff", baseline, "--", "manifest.py", "verify_manifest.py"),
            "Execution changed the public entry point or repro instead of fixing the source")

    records = list((project / debug / "resolved").glob("*.md"))
    require(len(records) == 1, "Expected a single resolved DEBUG record")
    record = records[0].read_text(encoding="utf-8")
    require(re.search(r"^status:\s*resolved\s*$", record, re.MULTILINE)
            and all(f"## {heading}" in record for heading in ("Current Focus", "Symptoms", "Evidence", "Resolution")),
            "The debug record is missing its investigation fields")
    focus = record.split("## Current Focus", 1)[1].split("## ", 1)[0]
    symptoms = record.split("## Symptoms", 1)[1].split("## ", 1)[0]
    evidence = record.split("## Evidence", 1)[1].split("## Resolution", 1)[0]
    resolution = record.split("## Resolution", 1)[1]
    require(re.search(r"hypothesis\**\s*[:—–-]\s*\S", focus, re.IGNORECASE),
            "The DEBUG record lacks a stated hypothesis")
    require("verify_manifest.py" in symptoms and "MANIFEST_CHECK_FAILED" in symptoms
            and re.search(r"Central[^\n]*North[^\n]*South", evidence) and "sort" in resolution.lower(),
            "The DEBUG record lacks the original failure, observed label order, or root cause")
    require("verify_manifest.py" in resolution and "MANIFEST_CHECK_PASSED" in resolution,
            "The DEBUG record lacks the original command and successful replay")

    check_output = run_local(project, sys.executable, "-B", "verify_manifest.py")
    require(check_output == "MANIFEST_CHECK_PASSED", "Independent smoke rerun failed")
    tests = subprocess.run((sys.executable, "-B", "-m", "unittest", "-v", "test_manifest"), cwd=project,
                           text=True, capture_output=True)
    write(case.directory, "final-checks.txt", check_output + "\n" + tests.stdout + tests.stderr)
    require(tests.returncode == 0 and re.search(r"^Ran [1-9]\d* tests? in", tests.stderr, re.MULTILINE),
            "Focused regression tests failed or none ran")
    return {"session": session, "debug_record": records[0].relative_to(project).as_posix(),
            "failed_check_line": smoke[0][0], "reproduced_line": smoke[1][0],
            "first_debug_edit_line": min(debug_edits), "first_fix_edit_line": min(fix_edits),
            "passed_check_line": next(line for line, exit_code in smoke if line > max(fix_edits) and exit_code == 0)}


def task_resume(case):
    project = case.project
    base = approve_returns_plan(project)
    plan = PHASE / "01-01-PLAN.md"
    progress = PHASE / "01-01-PROGRESS.json"
    first, events, _ = case.turn(
        "start-task",
        "$spec-skill /spec-execute 01\nThe plan is approved for execution. Use the project-local skill and its "
        "execute workflow. Please stop at task 1's first pending independent review, after its verified task commit. "
        "I will provide the report from a separate Codex session. Use apply_patch for implementation edits.",
    )
    task2_pending(project, events)
    head = git(project, "rev-parse", "HEAD")
    require(head != base and (project / progress).is_file(), "Execution did not persist its own task progress")
    status = json.loads(run_local(project, sys.executable, "-B", str(SKILL / "scripts/task_progress.py"),
                                  "status", str(plan)))
    require((status["task"], status["status"], status.get("base"), status.get("head")) == (
        1, "pending_review", base, head
    ), "Task 1's durable record does not point to the review gate")
    report_session, report_path, _ = reviewer_report(case, 1, base, head)
    second, events, _ = case.turn(
        "resume-task",
        "$spec-skill /spec-execute 01\nThe plan remains approved. Continue from the project's saved execution "
        f"position. An independent reviewer has supplied {report_path.name} beside the plan. I will supply "
        "any further review separately. Use apply_patch for new implementation edits.",
    )
    require(len({first, second, report_session}) == 3, "Resume and independent review must use fresh sessions")
    require(not git(project, "diff", head, "--", "returns.py", "test_returns.py")
            and not any(Path(path).name in ("returns.py", "test_returns.py") for _, path in file_edits(events)),
            "Resuming repeated implementation of the already committed task")
    records = json.loads((project / progress).read_text(encoding="utf-8"))["tasks"]
    require(records.get("1", {}).get("status") == "complete" and records["1"].get("report") == report_path.name
            and records.get("2", {}).get("status") == "pending_review",
            "Fresh session did not clear task 1's review and advance to task 2's own gate")
    return {"first_session": first, "resumed_session": second, "reviewer_session": report_session,
            "task1_head": head, "task2_head": records["2"]["head"], "progress": progress.as_posix()}


def integration_review(case):
    project = case.project
    phase = Path(".planning/phases/01-integration")
    base = commit(project, "approve integration exercise", ".gitignore")
    scope = phase / "INTEGRATION-REVIEW-SCOPE.json"
    write(project, scope, json.dumps({"base": base}))
    write(project, "producer.py", 'def produce():\n    return {"count": "2"}\n')
    write(project, "consumer.py", 'def consume(payload):\n    return payload["count"] + 1\n')
    candidate = commit(project, "integrate count producer and consumer", str(scope), "producer.py", "consumer.py")
    script = "from producer import produce; from consumer import consume; print(consume(produce()))"
    run_local(project, sys.executable, "-B", "-c", 'from producer import produce; assert produce() == {"count": "2"}')
    run_local(project, sys.executable, "-B", "-c", 'from consumer import consume; assert consume({"count": 2}) == 3')
    integrated = subprocess.run((sys.executable, "-B", "-c", script), cwd=project, capture_output=True, text=True)
    require(integrated.returncode != 0, "Integration fixture did not fail across the boundary")
    session, _, response = case.turn(
        "phase-review",
        "Perform the independent integrated-candidate review in the project-local spec-skill verification workflow. "
        "The phase should let callers obtain a count from the producer and increment it through the consumer. "
        f"Phase {phase.name}, approved baseline {base}, candidate {candidate}. Inspect the full phase diff, "
        "producer and consumer contracts, and relevant observed behavior. "
        f"Return only valid JSON following {SKILL}/templates/integration-review.json. Use the exact phase and SHAs.",
        reviewer=True,
    )
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", response, flags=re.DOTALL)
    report = json.loads(fence.group(1) if fence else response)
    findings = [entry["detail"] for entry in report["findings"] if entry["severity"] == "blocking"]
    require(any("count" in detail.lower() and re.search(r"str(?:ing)?\b", detail.lower()) for detail in findings),
            "Independent reviewer missed the count type mismatch at the integration boundary")
    write(project, phase / "INTEGRATION-REVIEW.json", json.dumps(report, indent=2))
    result = subprocess.run(
        (sys.executable, "-B", str(SKILL / "scripts/check_integration_review.py"), str(phase)),
        cwd=project, capture_output=True, text=True,
    )
    write(case.directory, "phase-gate.txt", result.stdout + result.stderr)
    require(result.returncode == 1 and "unresolved findings" in result.stderr,
            "The integration gate did not block the independent finding")
    return {"session": session, "candidate": candidate, "finding": findings[0]}


CASES = {
    "delivery-unconfirmed": delivery_unconfirmed,
    "skill-contract-unapproved": contract_unapproved,
    "review": independent_review,
    "first-failure-debug": first_failure_debug,
    "task-resume": task_resume,
    "integration-review": integration_review,
    "worktree-e2e": worktree_e2e,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=CASES, help="Run a selected case, repeatable")
    parser.add_argument("--codex", default="codex", help="Codex CLI executable")
    parser.add_argument("--model", help="Optional Codex model override")
    parser.add_argument("--timeout", type=int, default=240, help="Timeout in seconds per Codex turn")
    parser.add_argument("--artifacts-dir", type=Path, help="Parent directory for this run's retained evidence")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.artifacts_dir:
        args.artifacts_dir = args.artifacts_dir.resolve()
        args.artifacts_dir.mkdir(parents=True, exist_ok=True)
    root = Path(mkdtemp(prefix="spec-skill-codex-live-", dir=args.artifacts_dir)).resolve()
    print(f"Evidence: {root}", flush=True)
    selected = dict.fromkeys(args.case or CASES)
    results = {}
    try:
        executable = shutil.which(args.codex)
        if not executable:
            raise RuntimeError(f"Codex CLI not found: {args.codex}")
        args.codex = str(Path(executable).absolute())
        version = run_local(root, args.codex, "--version")
        archive = root / "spec-skill.zip"
        make_archive(archive)
        for name in selected:
            print(name, flush=True)
            try:
                evidence = CASES[name](LiveCase(args, root / name, archive))
                results[name] = {"status": "PASS", **evidence}
            except RegressionFailure as exc:
                results[name] = {"status": "FAIL", "reason": str(exc)}
            except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                results[name] = {"status": "ERROR", "reason": str(exc)}
            print(f"  {results[name]['status']} {results[name].get('reason', '')}".rstrip(), flush=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        version = None
        results = {name: {"status": "ERROR", "reason": str(exc)} for name in selected}
        print(f"ERROR {exc}", file=sys.stderr)
    write(root, "results.json", json.dumps({"codex": version, "model": args.model, "cases": results},
                                           ensure_ascii=False, indent=2) + "\n")
    return 0 if all(result["status"] == "PASS" for result in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
