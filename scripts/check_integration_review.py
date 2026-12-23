#!/usr/bin/env python3
"""Check independent review of the approved integrated phase candidate."""

import argparse
import json
from pathlib import Path

if __package__:
    from .check_task_review import review_blockers
    from .task_progress import full_sha, git
else:
    from check_task_review import review_blockers
    from task_progress import full_sha, git


SCOPE = "INTEGRATION-REVIEW-SCOPE.json"
REPORT = "INTEGRATION-REVIEW.json"


def check_integration_review(phase, candidate=None):
    phase = phase.resolve()
    root = Path(git(phase, "rev-parse", "--show-toplevel"))
    prefix = phase.relative_to(root)
    if prefix.parts[:2] != (".planning", "phases") or len(prefix.parts) != 3:
        raise ValueError("Provide the phase directory under .planning/phases.")
    head = git(root, "rev-parse", "--verify", "HEAD")
    scope = (prefix / SCOPE).as_posix()
    current_scope = git(root, "ls-tree", "--name-only", head, "--", scope)
    if not current_scope:
        if (phase / SCOPE).exists():
            raise ValueError("Commit the approved integration review scope before checking.")
        if candidate or (phase / REPORT).exists():
            raise ValueError("The approved integration review scope is missing from HEAD.")
        return None
    candidate = candidate or head
    if not full_sha(candidate):
        raise ValueError("Use the full integrated candidate SHA.")
    git(root, "merge-base", "--is-ancestor", candidate, head)
    if git(root, "diff", candidate, "--", scope):
        raise ValueError("Review scope changed after the candidate. Review the current candidate.")
    data = json.loads(git(root, "show", f"{candidate}:{scope}"))
    if not isinstance(data, dict) or not full_sha(data.get("base")):
        raise ValueError("Review scope requires the approved baseline commit SHA.")
    base = data["base"]
    git(root, "merge-base", "--is-ancestor", base, candidate)

    number = phase.name.split("-", 1)[0]
    metadata = {(prefix / name).as_posix() for name in (REPORT, f"{number}-VERIFICATION.md", f"{number}-UAT.md")}
    metadata.update({".planning/STATE.md", ".planning/ROADMAP.md"})
    changed = set(git(root, "diff", "--no-renames", "--name-only", "-z", candidate, "--").split("\0"))
    changed.update(git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    changed.discard("")
    unreviewed = changed - metadata
    if unreviewed:
        raise ValueError(f"Changes after the reviewed candidate: {', '.join(sorted(unreviewed))}.")

    report = json.loads((phase / REPORT).read_text(encoding="utf-8"))
    if not isinstance(report, dict) or (report.get("phase"), report.get("base"), report.get("head")) != (
        phase.name, base, candidate
    ):
        raise ValueError("Review must match the phase, approved baseline, and integrated candidate. Request a fresh review.")
    blockers = review_blockers(report)
    if blockers:
        raise ValueError("Integration review has unresolved findings: " + " | ".join(blockers))
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", type=Path)
    parser.add_argument("--candidate", help="Reviewed SHA when HEAD has advanced by verification metadata only")
    args = parser.parse_args()
    try:
        candidate = check_integration_review(args.phase, args.candidate)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Integration review blocked: {exc}\n")
    if candidate is None:
        print("Integration review not configured for this phase.")
    else:
        print(f"Integration review passed at {candidate}.")


if __name__ == "__main__":
    main()
