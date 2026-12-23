#!/usr/bin/env python3
"""
Git Worktree Manager for Spec-Skill

Creates and manages git worktrees for independent spec plans. The script keeps
operations conservative: merge targets must be clean, worktree branches must be
clean before merge, and cleanup requires --force.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

if __package__:
    from .check_task_review import check_review
    from .task_progress import plan_digest, progress_records
    from .validate_plan import implementation_tasks, parse_frontmatter
else:
    from check_task_review import check_review
    from task_progress import plan_digest, progress_records
    from validate_plan import implementation_tasks, parse_frontmatter


DEFAULT_BASE_DIR = "../.spec-worktrees"
DEFAULT_BRANCH_PREFIX = "spec/"
MANIFEST = ".planning/worktree-release.json"
CHECKS = {"automated", "plan_trace", "must_haves", "domain_trace"}


class CommandError(RuntimeError):
    pass


def run_git(args: List[str], cwd: Optional[Path] = None, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise CommandError(f"git {' '.join(args)} failed: {detail}")
    return result


def repo_root() -> Path:
    result = run_git(["rev-parse", "--show-toplevel"])
    return Path(result.stdout.strip()).resolve()


def current_branch(root: Path) -> str:
    result = run_git(["branch", "--show-current"], cwd=root)
    branch = result.stdout.strip()
    if not branch:
        raise CommandError("Current HEAD is detached; pass --target explicitly for merge operations.")
    return branch


def sanitize_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip()).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        raise CommandError("Name must contain at least one alphanumeric character.")
    if ".." in slug or "/" in slug or "\\" in slug:
        raise CommandError("Name produced an unsafe slug.")
    return slug[:80]


def ensure_clean(cwd: Path, label: str) -> None:
    result = run_git(["status", "--porcelain"], cwd=cwd)
    if result.stdout.strip():
        raise CommandError(
            f"{label} is not clean:\n{result.stdout.strip()}\n"
            "Review git status --short and preserve unrelated changes. Retry from the clean candidate checkout."
        )


def branch_commit(root: Path, branch: str) -> str:
    result = run_git(["show-ref", "--verify", "--hash", f"refs/heads/{branch}"], cwd=root, check=False)
    if result.returncode:
        raise CommandError(f"Local branch not found: {branch}")
    return result.stdout.strip()


def read_json(root: Path, commit: str, path: str) -> dict:
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate key: {key}")
            result[key] = value
        return result

    result = run_git(["show", f"{commit}:{path}"], cwd=root, check=False)
    if result.returncode:
        next_step = ("Commit the release scope on the target branch and retry." if path == MANIFEST
                     else "Verify the source commit and commit its evidence receipt before retrying.")
        raise CommandError(f"Missing committed {path} at {commit}. {next_step}")
    try:
        data = json.loads(result.stdout, object_pairs_hook=unique_keys)
        if not isinstance(data, dict):
            raise ValueError("expected an object")
        return data
    except ValueError as exc:
        raise CommandError(f"Invalid {path}: {exc}") from exc


def manifest_plans(root: Path, candidate: str, target: str) -> dict:
    manifest = read_json(root, candidate, MANIFEST)
    if manifest.get("target") != target or not isinstance(manifest.get("plans"), list):
        raise CommandError(f"{MANIFEST} must declare target {target} and a plans array")
    plans = {}
    branches = set()
    for plan in manifest["plans"]:
        if not isinstance(plan, dict):
            raise CommandError(f"Invalid plan entry in {MANIFEST}")
        plan_id, branch = plan.get("id"), plan.get("branch")
        feature, use_cases = plan.get("feature"), plan.get("use_cases")
        summary, base = plan.get("summary"), plan.get("base_commit")
        if (
            not isinstance(plan_id, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", plan_id)
            or not isinstance(branch, str) or branch == target
            or run_git(["check-ref-format", f"refs/heads/{branch}"], cwd=root, check=False).returncode
            or not isinstance(feature, str) or not feature.strip()
            or not isinstance(use_cases, list)
            or any(not isinstance(case, str) or not case.strip() for case in use_cases)
            or len(set(use_cases)) != len(use_cases)
            or not isinstance(summary, str)
            or not re.fullmatch(r"\.planning/phases/(?:[\w.-]+/)*[\w.-]*SUMMARY\.md", summary)
            or ".." in summary.split("/")
            or not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base)
            or not isinstance(plan.get("conversational_uat", False), bool)
            or not isinstance(plan.get("approved_plan_required", False), bool)
        ):
            raise CommandError(f"Invalid plan entry for {plan_id!r} in {MANIFEST}")
        if plan_id in plans or branch in branches:
            raise CommandError(f"Duplicate plan or branch in {MANIFEST}: {plan_id} / {branch}")
        plans[plan_id] = plan
        branches.add(branch)
    return plans


def is_ancestor(root: Path, older: str, newer: str) -> bool:
    result = run_git(["merge-base", "--is-ancestor", older, newer], cwd=root, check=False)
    if result.returncode not in (0, 1):
        raise CommandError(f"Cannot compare commits {older} and {newer}: {result.stderr.strip()}")
    return result.returncode == 0


def approved_plan(root, plan):
    summary = Path(plan["summary"])
    path = summary.with_name(f'{plan["id"]}-PLAN.md').as_posix()
    result = run_git(["show", f'{plan["base_commit"]}:{path}'], cwd=root, check=False)
    if result.returncode and plan.get("approved_plan_required"):
        raise CommandError(f"Missing approved PLAN at the declared base: {path}")
    return path, result.stdout if result.returncode == 0 else ""


def verify_dependencies(root, plan, plans, target):
    _, text = approved_plan(root, plan)
    worktree = parse_frontmatter(text).get("worktree", {})
    dependencies = worktree.get("merge_after", []) if isinstance(worktree, dict) else None
    if not isinstance(dependencies, list) or any(not isinstance(dep, str) or not dep.strip() for dep in dependencies):
        raise CommandError(f'Invalid merge_after in the approved PLAN {plan["id"]}')
    by_branch = {entry["branch"]: entry for entry in plans.values()}
    for name in dependencies:
        dependency = plans.get(name) or by_branch.get(name)
        if dependency is None or dependency["id"] == plan["id"]:
            raise CommandError(f'Invalid merge_after dependency {name} for {plan["id"]}')
        head = branch_commit(root, dependency["branch"])
        if head == dependency["base_commit"] or not is_ancestor(root, head, target):
            raise CommandError(f'Merge dependency {dependency["id"]} before {plan["id"]}')
        verify_evidence(root, dependency, head)


def verify_reviewed_tasks(root, plan, tested, path, text):
    if parse_frontmatter(text).get("task_review") != "required":
        return
    plan_id = plan["id"]
    directory = Path(path).parent
    tasks = implementation_tasks(text)
    progress = (directory / f"{plan_id}-PROGRESS.json").as_posix()
    if plan.get("approved_plan_required") or run_git(["ls-tree", "--name-only", tested, "--", progress], cwd=root).stdout:
        data = read_json(root, tested, progress)
    else:
        data = progress_from_legacy_reviews(root, tested, plan_id, directory, text)
    try:
        records = progress_records(data, plan_id, text)
        if not tasks or any(records.get(str(task), {}).get("status") != "complete" for task in tasks):
            raise ValueError("Every implementation task must have a passing review.")
        cursor = plan["base_commit"]
        for task in tasks:
            entry = records[str(task)]
            base, head = entry["base"], entry["head"]
            verify_no_unreviewed_changes(root, cursor, base)
            if not is_ancestor(root, base, head) or not is_ancestor(root, head, tested):
                raise ValueError(f"Task {task} review range is outside the tested history.")
            report = read_json(root, tested, (directory / entry["report"]).as_posix())
            blockers = check_review(report, plan_id, task, base, head)
            if blockers:
                raise ValueError(f"Task {task} review blocked: " + "; ".join(blockers))
            cursor = head
        verify_no_unreviewed_changes(root, cursor, tested)
    except ValueError as exc:
        raise CommandError(f"Required task reviews for {plan_id}: {exc}") from exc


def progress_from_legacy_reviews(root, tested, plan_id, directory, text):
    files = run_git(["ls-tree", "-r", "--name-only", tested, "--", directory.as_posix()], cwd=root).stdout
    latest = {}
    pattern = re.compile(rf"{re.escape(plan_id)}-TASK-([1-9]\d*)-REVIEW-([1-9]\d*)\.json")
    for path in map(Path, files.splitlines()):
        match = pattern.fullmatch(path.name)
        if path.parent == directory and match:
            task, round_number = match.groups()
            if task not in latest or int(round_number) > latest[task][0]:
                latest[task] = int(round_number), path
    records = {}
    for task, (_, path) in latest.items():
        report = read_json(root, tested, path.as_posix())
        records[task] = {"status": "complete", "base": report.get("base"), "head": report.get("head"),
                         "report": path.name}
    return {"plan": plan_id, "plan_digest": plan_digest(text), "tasks": records}


def verify_no_unreviewed_changes(root, start, end):
    if not is_ancestor(root, start, end):
        raise ValueError("Task review ranges must follow implementation history in order.")
    changed = run_git(["diff", "--no-renames", "--name-only", start, end, "--", ".", ":(exclude,top).planning/**",
                       ":(exclude,top).continue-here.md"], cwd=root).stdout
    if changed.strip():
        raise ValueError("Unreviewed changes outside the recorded task ranges: " + changed.strip())


def verify_evidence(root: Path, plan: dict, source: str) -> None:
    plan_id = plan["id"]
    path = f".planning/worktree-evidence/{plan_id}.json"
    receipt = read_json(root, source, path)
    tested = receipt.get("tested_commit")
    parents = run_git(["rev-list", "--parents", "-n", "1", source], cwd=root).stdout.split()[1:]
    if receipt.get("plan_id") != plan_id or len(parents) != 1 or tested != parents[0]:
        raise CommandError(f"Stale or mismatched evidence for {plan_id}: expected receipt directly after tested commit")
    changed = run_git(["diff", "--no-renames", "--name-only", "-z", tested, source], cwd=root).stdout
    if changed != f"{path}\0":
        raise CommandError(f"Evidence commit for {plan_id} must change only {path}")
    if tested == plan["base_commit"] or not is_ancestor(root, plan["base_commit"], tested):
        raise CommandError(f"Tested commit for {plan_id} is outside its declared base")
    summary = run_git(["show", f"{tested}:{plan['summary']}"], cwd=root, check=False)
    if summary.returncode or not summary.stdout.strip():
        raise CommandError(f"Missing committed plan summary for {plan_id}: {plan['summary']}")
    checks = receipt.get("checks")
    required = CHECKS | ({"conversational_uat"} if plan.get("conversational_uat") else set())
    if not isinstance(checks, dict) or set(checks) != required or any(value != "passed" for value in checks.values()):
        raise CommandError(f"Required verification checks must pass for {plan_id}: {', '.join(sorted(required))}")
    journeys = receipt.get("agent_uat")
    if (
        not isinstance(journeys, dict) or set(journeys) != set(plan["use_cases"])
        or any(
            not isinstance(entry, dict) or entry.get("result") != "passed"
            or not isinstance(entry.get("evidence"), str) or not entry["evidence"].strip()
            for entry in journeys.values()
        )
    ):
        raise CommandError(f"Every declared user journey must pass Agent Experience UAT for {plan_id}")
    path, text = approved_plan(root, plan)
    if text and run_git(["diff", "--name-only", plan["base_commit"], tested, "--", path], cwd=root).stdout.strip():
        raise CommandError(f"The worktree changed the target-approved PLAN: {path}")
    verify_reviewed_tasks(root, plan, tested, path, text)


def branch_exists(root: Path, branch: str) -> bool:
    result = run_git(["rev-parse", "--verify", "--quiet", branch], cwd=root, check=False)
    return result.returncode == 0


def parse_worktrees(root: Path) -> List[Dict[str, str]]:
    result = run_git(["worktree", "list", "--porcelain"], cwd=root)
    entries: List[Dict[str, str]] = []
    current: Dict[str, str] = {}
    for line in result.stdout.splitlines():
        if not line:
            if current:
                entries.append(current)
                current = {}
            continue
        key, _, value = line.partition(" ")
        current[key] = value
    if current:
        entries.append(current)
    return entries


def find_worktree_for_branch(root: Path, branch: str) -> Optional[Path]:
    for entry in parse_worktrees(root):
        if entry.get("branch") == f"refs/heads/{branch}":
            return Path(entry["worktree"]).resolve()
    return None


def create_worktree(args: argparse.Namespace) -> None:
    root = repo_root()
    phase = sanitize_slug(args.phase)
    plan = sanitize_slug(args.plan)
    name = sanitize_slug(args.name)
    branch = args.branch or f"{args.branch_prefix}{phase}-{plan}-{name}"
    path = Path(args.path) if args.path else Path(args.base_dir) / f"{phase}-{plan}-{name}"
    path = (root / path).resolve() if not path.is_absolute() else path.resolve()
    base = args.base or "HEAD"

    if branch_exists(root, branch):
        raise CommandError(f"Branch already exists: {branch}")
    if path.exists() and any(path.iterdir()):
        raise CommandError(f"Worktree path already exists and is not empty: {path}")

    ensure_clean(root, "Base worktree")
    path.parent.mkdir(parents=True, exist_ok=True)
    run_git(["worktree", "add", "-b", branch, str(path), base], cwd=root)
    print(f"Created worktree")
    print(f"  branch: {branch}")
    print(f"  path: {path}")
    print(f"  base: {base}")


def list_worktrees(_: argparse.Namespace) -> None:
    root = repo_root()
    entries = parse_worktrees(root)
    if not entries:
        print("No worktrees found.")
        return
    for entry in entries:
        branch = entry.get("branch", "detached").replace("refs/heads/", "")
        print(f"{entry.get('worktree')}  {branch}  {entry.get('HEAD', '')}")


def status_worktrees(_: argparse.Namespace) -> None:
    root = repo_root()
    for entry in parse_worktrees(root):
        path = Path(entry["worktree"])
        branch = entry.get("branch", "detached").replace("refs/heads/", "")
        status = run_git(["status", "--short", "--branch"], cwd=path).stdout.rstrip()
        print(f"\n## {branch}")
        print(f"path: {path}")
        print(status or "clean")


def merge_check(args: argparse.Namespace) -> tuple:
    root = repo_root()
    target = args.target or current_branch(root)
    branch = args.branch

    if target == branch:
        raise CommandError("Target branch and source branch are the same. Run from the target worktree or pass --target.")

    target_commit = branch_commit(root, target)
    source = branch_commit(root, branch)
    if current_branch(root) != target:
        raise CommandError(f"Run merge checks from the {target} worktree")
    ensure_clean(root, "Target worktree")
    worktree_path = find_worktree_for_branch(root, branch)
    if worktree_path:
        ensure_clean(worktree_path, f"Worktree branch {branch}")
    plans = manifest_plans(root, target_commit, target)
    plan = next((item for item in plans.values() if item["branch"] == branch), None)
    if plan is None:
        raise CommandError(f"Branch {branch} is not registered in {MANIFEST}")
    if not is_ancestor(root, plan["base_commit"], target_commit):
        raise CommandError(f"Declared base for {plan['id']} is not in the target history")
    verify_dependencies(root, plan, plans, target_commit)
    verify_evidence(root, plan, source)

    if run_git(["diff", "--name-only", f"{target_commit}...{source}", "--", MANIFEST], cwd=root).stdout:
        raise CommandError(f"The worktree must not modify the target-owned {MANIFEST}")
    run_git(["diff", "--check", f"{target_commit}...{source}"], cwd=root)
    commits = run_git(["rev-list", "--count", f"{target_commit}..{source}"], cwd=root).stdout.strip()
    changed = run_git(["diff", "--name-only", f"{target_commit}...{source}"], cwd=root).stdout.strip()
    print("Merge check passed")
    print(f"  target: {target}")
    print(f"  branch: {branch}")
    print(f"  commits ahead: {commits}")
    print("  changed files:")
    print(changed or "    none")
    return target_commit, source


def release_check(args: argparse.Namespace) -> None:
    root = repo_root()
    target = args.target or current_branch(root)
    candidate = branch_commit(root, target)
    if args.candidate is not None and args.candidate != candidate:
        raise CommandError("Release candidate changed; rerun preflight and obtain fresh exclusion approval")
    if current_branch(root) != target:
        raise CommandError(f"Run release-check from the {target} worktree")
    ensure_clean(root, "Release worktree")
    plans = manifest_plans(root, candidate, target)
    refs = run_git(["for-each-ref", "--format=%(refname:strip=2)", "refs/heads"], cwd=root).stdout.splitlines()
    registered = {plan["branch"] for plan in plans.values()}
    unknown = [name for name in refs if name != target and name.startswith(DEFAULT_BRANCH_PREFIX)
               and name not in registered and not is_ancestor(root, branch_commit(root, name), candidate)]
    blockers = [f"Unregistered unmerged worktree branch: {name}" for name in unknown]
    unmerged = {}
    for plan_id, plan in plans.items():
        branch, base = plan["branch"], plan["base_commit"]
        label = f"{plan_id} ({branch}): {plan['feature']} [use cases: {', '.join(plan['use_cases']) or 'none'}]"
        try:
            source = branch_commit(root, branch)
            if not is_ancestor(root, base, candidate) or not is_ancestor(root, base, source):
                raise CommandError("Declared base is not in both source and candidate history")
            if source != base and is_ancestor(root, source, candidate):
                verify_dependencies(root, plan, plans, candidate)
                verify_evidence(root, plan, source)
                continue
            total = run_git(["rev-list", "--count", f"{base}..{source}"], cwd=root).stdout
            outside = run_git(["rev-list", "--count", f"{base}..{source}", "--not", candidate], cwd=root).stdout
            if total != outside:
                raise CommandError("Candidate already contains part of this branch; cannot exclude it")
            reason = "not merged"
            try:
                verify_evidence(root, plan, source)
                reason = "verified but not merged"
            except CommandError as exc:
                reason = f"not merged; {exc}"
            unmerged[plan_id] = f"{label}: {reason}"
        except CommandError as exc:
            blockers.append(f"{label}: {exc}")

    excluded = set(args.exclude_plan)
    if unmerged:
        print("Worktree features outside the release candidate's merge history:")
        for detail in unmerged.values():
            print(f"- {detail}")
    if excluded != set(unmerged):
        blockers.append("Merge all plans or provide explicit user approval for exactly the listed exclusions")
    if excluded and (not args.approval or not args.approval.strip()):
        blockers.append("Explicit user approval is required for exclusions (--approval)")
    if excluded and args.candidate is None:
        blockers.append("Pin exclusions to the preflight commit with --candidate")
    if blockers:
        raise CommandError(f"Release blocked for {target}: {candidate}\n" + "\n".join(f"- {item}" for item in blockers))
    if excluded:
        print(f"Approved exclusions: {', '.join(sorted(excluded))}; approval: {args.approval}")
    if branch_commit(root, target) != candidate:
        raise CommandError("Release target changed during the check; rerun it")
    print(f"Release check passed for {target}: {candidate}")


def merge_branch(args: argparse.Namespace) -> None:
    root = repo_root()
    target = args.target or current_branch(root)
    branch = args.branch
    target_commit, source = merge_check(args)
    if current_branch(root) != target or branch_commit(root, target) != target_commit:
        raise CommandError("Target changed during merge check; rerun verification")

    merge_args = ["merge"]
    if args.ff_only:
        merge_args.append("--ff-only")
    else:
        merge_args.append("--no-ff")
    merge_args.append(source)
    run_git(merge_args, cwd=root)
    print(f"Merged {branch} into {target}")


def cleanup_worktree(args: argparse.Namespace) -> None:
    if not args.force:
        raise CommandError("cleanup requires --force.")
    root = repo_root()
    path = Path(args.path).resolve()
    run_git(["worktree", "remove", str(path)], cwd=root)
    print(f"Removed worktree: {path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage spec-skill git worktrees.")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create", help="Create a worktree branch for a plan.")
    create.add_argument("--phase", required=True)
    create.add_argument("--plan", required=True)
    create.add_argument("--name", required=True)
    create.add_argument("--branch")
    create.add_argument("--path")
    create.add_argument("--base")
    create.add_argument("--base-dir", default=DEFAULT_BASE_DIR)
    create.add_argument("--branch-prefix", default=DEFAULT_BRANCH_PREFIX)
    create.set_defaults(func=create_worktree)

    list_cmd = sub.add_parser("list", help="List git worktrees.")
    list_cmd.set_defaults(func=list_worktrees)

    status = sub.add_parser("status", help="Show status for all worktrees.")
    status.set_defaults(func=status_worktrees)

    check = sub.add_parser("merge-check", help="Check whether a branch is ready to merge.")
    check.add_argument("--branch", required=True)
    check.add_argument("--target")
    check.set_defaults(func=merge_check)

    merge = sub.add_parser("merge", help="Merge a verified branch into target.")
    merge.add_argument("--branch", required=True)
    merge.add_argument("--target")
    merge.add_argument("--ff-only", action="store_true")
    merge.set_defaults(func=merge_branch)

    cleanup = sub.add_parser("cleanup", help="Remove a worktree path.")
    cleanup.add_argument("--path", required=True)
    cleanup.add_argument("--force", action="store_true")
    cleanup.set_defaults(func=cleanup_worktree)

    release = sub.add_parser("release-check", help="Require a verified, committed release scope before build/export/publish.")
    release.add_argument("--target")
    release.add_argument("--candidate", help="Expected full target commit from preflight; required for exclusions.")
    release.add_argument("--fail-on-unmerged", action="store_true", help="Compatibility flag; strict by default.")
    release.add_argument("--exclude-plan", action="append", default=[])
    release.add_argument("--approval", help="User approval reference or exact confirmation for the exclusions.")
    release.set_defaults(func=release_check)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except CommandError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
