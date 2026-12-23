#!/usr/bin/env python3
"""Record the durable execution position of one approved PLAN."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

if __package__:
    from .check_task_review import check_review
    from .validate_plan import implementation_tasks, parse_frontmatter
else:
    from check_task_review import check_review
    from validate_plan import implementation_tasks, parse_frontmatter


def plan_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def full_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value) is not None


def progress_records(data, plan_id, text):
    if not isinstance(data, dict) or (data.get("plan"), data.get("plan_digest")) != (plan_id, plan_digest(text)):
        raise ValueError("Progress belongs to a different PLAN revision. Reconcile it against the approved PLAN.")
    records = data.get("tasks")
    if not isinstance(records, dict):
        raise ValueError("Progress tasks must be an object.")
    numbers = [str(number) for number in implementation_tasks(text)]
    if set(records) != set(numbers[:len(records)]):
        raise ValueError("Progress must cover a prefix of the PLAN's implementation tasks.")
    review_required = parse_frontmatter(text).get("task_review") == "required"
    for number in numbers:
        if number not in records:
            break
        entry = records[number]
        if not isinstance(entry, dict) or entry.get("status") not in ("active", "pending_review", "complete"):
            raise ValueError(f"Invalid task {number} progress.")
        status = entry["status"]
        if not full_sha(entry.get("base")) or (status != "active" and not full_sha(entry.get("head"))):
            raise ValueError(f"Task {number} progress requires full commit SHAs.")
        debug = entry.get("debug")
        if debug is not None and (
            not isinstance(debug, str) or not re.fullmatch(r"\.planning/debug/[^/\\]+\.md", debug)
        ):
            raise ValueError(f"Task {number} needs a project-relative debug record.")
        if status != "complete" and number != numbers[len(records) - 1]:
            raise ValueError(f"Task {number} must complete before the next implementation task starts.")
        if (status == "pending_review" or "report" in entry) and not review_required:
            raise ValueError(f"Task {number} has review evidence for a PLAN with review disabled.")
        if status == "complete" and review_required:
            name = entry.get("report")
            if not isinstance(name, str) or not re.fullmatch(
                rf"{re.escape(plan_id)}-TASK-{number}-REVIEW-[1-9]\d*\.json", name
            ):
                raise ValueError(f"Task {number} needs its passing review report.")
    return records


def git(directory, *args):
    result = subprocess.run(["git", *args], cwd=directory, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {' '.join(args)} failed.")
    return result.stdout.strip()


def write_progress(path, data):
    draft = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            draft = Path(output.name)
            json.dump(data, output, indent=2)
            output.write("\n")
        os.replace(draft, path)
    finally:
        if draft is not None:
            draft.unlink(missing_ok=True)


def next_task(text, records):
    for number in implementation_tasks(text):
        record = records.get(str(number), {"status": "not_started"})
        if record["status"] != "complete":
            return number, record
    return None, {"status": "complete"}


def has_uncommitted_changes(directory):
    root = git(directory, "rev-parse", "--show-toplevel")
    return bool(git(root, "status", "--porcelain", "--untracked-files=all", "--", ".",
                    ":(exclude,top).planning/**", ":(exclude,top).continue-here.md"))


def update_progress(plan_path, action, task=None, report=None, debug=None):
    plan_path = plan_path.resolve()
    if not plan_path.name.endswith("-PLAN.md"):
        raise ValueError("Provide the approved *-PLAN.md file.")
    plan_id = plan_path.name[:-len("-PLAN.md")]
    text = plan_path.read_text(encoding="utf-8")
    path = plan_path.with_name(f"{plan_id}-PROGRESS.json")
    data = {"plan": plan_id, "plan_digest": plan_digest(text), "tasks": {}}
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    records = progress_records(data, plan_id, text)
    number, entry = next_task(text, records)
    directory = plan_path.parent
    head = git(directory, "rev-parse", "--verify", "HEAD")
    for previous in records.values():
        git(directory, "merge-base", "--is-ancestor", previous["base"], head)
        if "head" in previous:
            git(directory, "merge-base", "--is-ancestor", previous["base"], previous["head"])
            git(directory, "merge-base", "--is-ancestor", previous["head"], head)

    if action == "status":
        status = entry["status"]
        if "debug" in entry and (Path(git(directory, "rev-parse", "--show-toplevel")) / entry["debug"]).is_file():
            status = "investigating"
        elif status == "pending_review" and (entry["head"] != head or has_uncommitted_changes(directory)):
            status = "verify_again"
        return {"task": number, **entry, "status": status, "current_head": head}

    if task is None or task != number:
        raise ValueError(f"Next implementation task is {number}; cannot update task {task}.")
    review_required = parse_frontmatter(text).get("task_review") == "required"
    if action in ("ready", "complete") and has_uncommitted_changes(directory):
        raise ValueError("Commit task implementation and tests before recording verified HEAD.")
    if action == "start":
        if entry["status"] != "not_started":
            raise ValueError("Task already started. Resume with its recorded base.")
        entry = {"status": "active", "base": head}
    elif action == "diagnose":
        root = Path(git(directory, "rev-parse", "--show-toplevel")).resolve()
        if entry["status"] == "not_started" or debug is None:
            raise ValueError("Start the task and give its active --debug record first.")
        debug = debug.resolve()
        if debug.parent != root / ".planning/debug" or not debug.is_file():
            raise ValueError("Use an existing active record in .planning/debug.")
        entry = {**entry, "debug": debug.relative_to(root).as_posix()}
    elif action == "ready":
        if not review_required or entry["status"] not in ("active", "pending_review"):
            raise ValueError("Only a started task requiring review can enter pending review.")
        entry = {"status": "pending_review", "base": entry["base"], "head": head}
    else:
        if entry["status"] == "not_started":
            raise ValueError("Start the task before recording completion.")
        if review_required:
            if entry["status"] != "pending_review" or entry["head"] != head or report is None:
                raise ValueError("Record current verified HEAD as ready and provide its independent review.")
            report = report.resolve()
            if report.parent != directory:
                raise ValueError("Keep the review report beside the PLAN.")
            blockers = check_review(json.loads(report.read_text(encoding="utf-8")), plan_id, task, entry["base"], head)
            if blockers:
                raise ValueError("Review blocked: " + "\n".join(blockers))
        elif report is not None:
            raise ValueError("This PLAN does not require a task review.")
        entry = {"status": "complete", "base": entry["base"], "head": head}
        if report is not None:
            entry["report"] = report.name
    records[str(task)] = entry
    progress_records(data, plan_id, text)
    write_progress(path, data)
    return {"task": task, **entry}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "start", "diagnose", "ready", "complete"))
    parser.add_argument("plan", type=Path)
    parser.add_argument("task", nargs="?", type=int)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--debug", type=Path)
    args = parser.parse_args()
    if args.report is not None and args.action != "complete":
        parser.error("--report applies to complete only")
    if args.debug is not None and args.action != "diagnose":
        parser.error("--debug applies to diagnose only")
    if args.action == "status" and args.task is not None:
        parser.error("status does not take a task position")
    if args.action != "status" and (args.task is None or args.task < 1):
        parser.error("Provide a positive task position")
    try:
        print(json.dumps(update_progress(args.plan, args.action, args.task, args.report, args.debug)))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Task progress blocked: {exc}\n")


if __name__ == "__main__":
    main()
