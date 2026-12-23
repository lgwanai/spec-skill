#!/usr/bin/env python3
"""Check a recorded independent review against the task and commits being closed."""

import argparse
import json
import re
from pathlib import Path


DIMENSIONS = ("spec_compliance", "code_quality")


def has_text(value):
    if not isinstance(value, str):
        return False
    value = value.strip()
    return bool(value) and not (value.startswith("<") and value.endswith(">"))


def check_review(report, plan, task, base, head):
    if not isinstance(report, dict):
        raise ValueError("Review must be a JSON object.")
    if report.get("plan") != plan or type(report.get("task")) is not int or report["task"] != task:
        raise ValueError("Review belongs to a different plan or task.")
    if report.get("base") != base or report.get("head") != head:
        raise ValueError("Review does not match the task's base and current head. Request a fresh review.")
    return review_blockers(report)


def review_blockers(report):
    if not has_text(report.get("reviewer")):
        raise ValueError("Review must identify the reviewer.")

    blockers = []
    for dimension in DIMENSIONS:
        result = report.get(dimension)
        if not isinstance(result, dict) or not has_text(result.get("evidence")):
            raise ValueError(f"{dimension} must include a verdict and evidence.")
        verdict = result.get("verdict")
        if verdict not in ("pass", "blocked", "unverified"):
            raise ValueError(f"{dimension} verdict must be pass, blocked, or unverified.")
        if verdict != "pass":
            blockers.append(f"{dimension}: {verdict} — {result['evidence']}")

    findings = report.get("findings")
    if not isinstance(findings, list):
        raise ValueError("Review must include a findings list.")
    for finding in findings:
        if (
            not isinstance(finding, dict)
            or finding.get("severity") not in ("blocking", "advisory")
            or finding.get("dimension") not in DIMENSIONS
            or not has_text(finding.get("detail"))
        ):
            raise ValueError("Each finding needs a valid severity, dimension, and detail.")
        if finding["severity"] == "blocking":
            blockers.append(f"{finding['dimension']}: {finding['detail']}")
    return blockers


def commit_sha(value):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
        raise argparse.ArgumentTypeError("expected a full Git commit SHA")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--plan", required=True, help="Plan ID from the PLAN filename, e.g. 01-02")
    parser.add_argument("--task", required=True, type=int, help="One-based task position in the PLAN")
    parser.add_argument("--base", required=True, type=commit_sha, help="HEAD recorded before the first task edit")
    parser.add_argument("--head", required=True, type=commit_sha, help="Current task commit, resolved from Git")
    args = parser.parse_args()
    if args.task < 1:
        parser.error("--task must be a positive task position")
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        blockers = check_review(report, args.plan, args.task, args.base, args.head)
    except (OSError, ValueError) as exc:
        print(f"Task review blocked: {exc}")
        return 1

    if blockers:
        print("Task review blocked:")
        for blocker in blockers:
            print(f"- {blocker}")
        return 1

    print(f"Task review passed for {args.plan} task {args.task} at {args.head}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
