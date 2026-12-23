#!/usr/bin/env python3
"""
Plan Validation Script for Spec-Driven Development

Validates executable PLAN.md files for the minimum structure required by
spec-skill execution: frontmatter fields, domain trace shape, must_haves, and
task-level execution tags.
"""

import ast
from itertools import combinations
import posixpath
import re
import sys
from pathlib import Path
from typing import Dict, List


STATUS_OK = 0
STATUS_WARNINGS = 0
STATUS_ERRORS = 1


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def extract_frontmatter(text: str) -> str:
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---", 4)
    if end == -1:
        return ""
    return text[4:end]


def parse_scalar(value: str):
    value = value.strip()
    if value in ("[]", ""):
        return []
    if value.startswith("[") and value.endswith("]"):
        try:
            parsed = ast.literal_eval(value)
            return parsed if isinstance(parsed, list) else value
        except Exception:
            return [item.strip().strip('"').strip("'") for item in value[1:-1].split(",") if item.strip()]
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    if value in ("true", "false"):
        return value == "true"
    if re.fullmatch(r"\d+", value):
        return int(value)
    return value


def parse_frontmatter(text: str) -> Dict:
    """Parse the small YAML subset used by PLAN.md frontmatter."""
    fm = extract_frontmatter(text)
    data: Dict = {}
    current_map = None
    current_list_key = None

    for raw_line in fm.splitlines():
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.split("#", 1)[0].rstrip()

        if indent == 0 and ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            if value.strip():
                data[key] = parse_scalar(value)
                current_map = None
                current_list_key = None
            else:
                data[key] = {}
                current_map = key
                current_list_key = None
            continue

        if current_map and indent == 2 and ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if value:
                data[current_map][key] = parse_scalar(value)
                current_list_key = None
            else:
                data[current_map][key] = []
                current_list_key = key
            continue

        if current_map and current_list_key and indent >= 4 and line.strip().startswith("- "):
            data[current_map][current_list_key].append(parse_scalar(line.strip()[2:]))

    return data


def as_list(value) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        if not value or value in {"N/A", "n/a"}:
            return []
        return [value]
    return [str(value)]


def find_plan_files(planning_dir: Path) -> List[Path]:
    return sorted((planning_dir / "phases").glob("**/*-PLAN.md"))


def has_placeholder(value) -> bool:
    if isinstance(value, str):
        return "[" in value and "]" in value
    if isinstance(value, list):
        return any(has_placeholder(item) for item in value)
    if isinstance(value, dict):
        return any(has_placeholder(item) for item in value.values())
    return False


def tag_value(block: str, tag: str) -> str:
    match = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, flags=re.DOTALL)
    return match.group(1).strip() if match else ""


def plan_tasks(text):
    body = tag_value(text, "tasks")
    for index, (attrs, task_body) in enumerate(re.findall(r"<task\b([^>]*)>(.*?)</task>", body, re.DOTALL), 1):
        task_type = re.search(r'type="([^"]+)"', attrs)
        yield index, task_type.group(1) if task_type else "auto", task_body


def implementation_tasks(text):
    return [number for number, kind, _ in plan_tasks(text) if not kind.startswith("checkpoint:")]


def string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)


def validate_schedule(plan_files, planning_dir, errors):
    plans = {}
    local_ids = {}
    for path in plan_files:
        plan_id = path.name[:-len("-PLAN.md")]
        if plan_id in plans:
            errors.append(f"Duplicate plan ID: {plan_id}.")
        plans[plan_id] = (path, parse_frontmatter(read_text(path)))
        short = plan_id.rsplit("-", 1)[-1]
        if short.isdecimal():
            local_ids[(path.parent, int(short))] = plan_id

    archived = {
        path.name[:-len("-SUMMARY.md")]
        for path in (planning_dir / "milestones").glob("**/*-SUMMARY.md")
    }
    graph = {}
    waves = {}
    for plan_id, (path, fields) in plans.items():
        dependencies = fields.get("depends_on", [])
        graph[plan_id] = []
        if string_list(dependencies):
            for dependency in dependencies:
                if dependency.isdecimal():
                    dependency = local_ids.get((path.parent, int(dependency)), dependency)
                if dependency not in plans and dependency not in archived:
                    errors.append(f"{plan_id}: unknown dependency {dependency}.")
                if dependency not in plans:
                    continue
                graph[plan_id].append(dependency)
                other_path, other = plans[dependency]
                wave, other_wave = fields.get("wave"), other.get("wave")
                if path.parent == other_path.parent and type(wave) is int and type(other_wave) is int:
                    if other_wave >= wave:
                        errors.append(f"{plan_id}: dependency {dependency} must be in an earlier wave.")
        wave = fields.get("wave")
        if type(wave) is int:
            waves.setdefault((path.parent, wave), []).append((plan_id, fields))

    visiting = set()
    checked = set()

    def check_cycle(plan_id):
        if plan_id in visiting:
            errors.append(f"Circular plan dependency involving {plan_id}.")
            return
        if plan_id not in checked:
            visiting.add(plan_id)
            for dependency in graph[plan_id]:
                check_cycle(dependency)
            visiting.remove(plan_id)
            checked.add(plan_id)

    for plan_id in graph:
        check_cycle(plan_id)
    for (_, wave), group in waves.items():
        for (left_id, left), (right_id, right) in combinations(group, 2):
            left_files = {posixpath.normpath(name) for name in as_list(left.get("files_modified"))}
            right_files = {posixpath.normpath(name) for name in as_list(right.get("files_modified"))}
            overlaps = {
                min(a, b, key=len) for a in left_files for b in right_files
                if a == b or a == "." or b == "." or a.startswith(b + "/") or b.startswith(a + "/")
            }
            if overlaps:
                errors.append(f"Wave {wave}: {left_id} and {right_id} share write paths: {', '.join(sorted(overlaps))}.")
            left_changes = set(as_list(left.get("interfaces_changed")))
            right_changes = set(as_list(right.get("interfaces_changed")))
            shared = (
                left_changes & (right_changes | set(as_list(right.get("interfaces_used"))))
                | right_changes & set(as_list(left.get("interfaces_used")))
            )
            if shared:
                errors.append(f"Wave {wave}: {left_id} and {right_id} share changed interfaces: "
                              f"{', '.join(sorted(shared))}.")


def validate_plan(plan_path: Path, project_path: Path, errors: List[str], warnings: List[str]) -> None:
    rel = plan_path.relative_to(project_path)
    text = read_text(plan_path)
    frontmatter = parse_frontmatter(text)

    if not extract_frontmatter(text):
        errors.append(f"{rel}: missing YAML frontmatter.")
        return

    required_fields = [
        "phase",
        "plan",
        "type",
        "wave",
        "depends_on",
        "files_modified",
        "autonomous",
        "requirements",
        "domain_trace",
        "must_haves",
    ]
    for field in required_fields:
        if field not in frontmatter:
            errors.append(f"{rel}: missing frontmatter field '{field}'.")

    if frontmatter.get("type") not in ("execute", "tdd"):
        errors.append(f"{rel}: type must be 'execute' or 'tdd'.")
    if type(frontmatter.get("wave")) is not int or frontmatter["wave"] < 1:
        errors.append(f"{rel}: wave must be a positive integer.")
    for field in ("depends_on", "files_modified", "interfaces_changed", "interfaces_used"):
        if not string_list(frontmatter.get(field, [])):
            errors.append(f"{rel}: {field} must be a list of nonempty strings.")
    if not isinstance(frontmatter.get("requirements"), list):
        errors.append(f"{rel}: requirements must be a list.")
    elif not frontmatter.get("requirements"):
        warnings.append(f"{rel}: requirements is empty; executable plans should trace to requirement IDs.")
    if not isinstance(frontmatter.get("autonomous"), bool):
        errors.append(f"{rel}: autonomous must be true or false.")
    if frontmatter.get("task_review", "off") not in ("off", "required"):
        errors.append(f"{rel}: task_review must be 'off' or 'required' when present.")

    worktree = frontmatter.get("worktree")
    if worktree is not None:
        if not isinstance(worktree, dict):
            errors.append(f"{rel}: worktree must be an object when present.")
            worktree = {}
        if "enabled" in worktree and not isinstance(worktree.get("enabled"), bool):
            errors.append(f"{rel}: worktree.enabled must be true or false.")
        for field in ("branch", "path", "merge_target"):
            if field in worktree and not isinstance(worktree.get(field), str):
                errors.append(f"{rel}: worktree.{field} must be a string.")
        if "merge_after" in worktree and not isinstance(worktree.get("merge_after"), list):
            errors.append(f"{rel}: worktree.merge_after must be a list.")
        if worktree.get("enabled"):
            for field in ("branch", "path"):
                if not worktree.get(field):
                    errors.append(f"{rel}: worktree.{field} is required when worktree.enabled is true.")

    domain_trace = frontmatter.get("domain_trace")
    if not isinstance(domain_trace, dict):
        errors.append(f"{rel}: domain_trace must be an object.")
        domain_trace = {}
    for field in ("interaction_gate", "use_cases", "actors", "concepts", "derived_access_rules"):
        if field not in domain_trace:
            errors.append(f"{rel}: domain_trace missing '{field}'.")
    if domain_trace.get("interaction_gate") not in ("required", "not_required"):
        errors.append(f"{rel}: domain_trace.interaction_gate must be 'required' or 'not_required'.")
    for field in ("use_cases", "actors", "concepts", "derived_access_rules"):
        if field in domain_trace and not isinstance(domain_trace.get(field), list):
            errors.append(f"{rel}: domain_trace.{field} must be a list.")

    must_haves = frontmatter.get("must_haves")
    if not isinstance(must_haves, dict):
        errors.append(f"{rel}: must_haves must be an object.")
        must_haves = {}
    for field in ("truths", "artifacts", "key_links"):
        if field not in must_haves:
            errors.append(f"{rel}: must_haves missing '{field}'.")
        elif not isinstance(must_haves.get(field), list):
            errors.append(f"{rel}: must_haves.{field} must be a list.")
    if must_haves and not any(as_list(must_haves.get(field)) for field in ("truths", "artifacts", "key_links")):
        warnings.append(f"{rel}: must_haves is empty; verification will not prove goal completion.")

    if has_placeholder(frontmatter):
        warnings.append(f"{rel}: frontmatter still contains template placeholders.")

    for required_block in ("objective", "execution_context", "context", "tasks", "verification", "success_criteria", "output"):
        if not re.search(rf"<{required_block}[^>]*>.*?</{required_block}>", text, flags=re.DOTALL):
            errors.append(f"{rel}: missing <{required_block}> block.")

    tasks = list(plan_tasks(text))
    if not tasks:
        errors.append(f"{rel}: no <task> blocks found.")

    for index, task_type, task_body in tasks:
        if task_type.startswith("checkpoint:"):
            if not re.search(r"<resume-signal>.*?</resume-signal>", task_body, flags=re.DOTALL):
                errors.append(f"{rel}: checkpoint task #{index} missing <resume-signal>.")
            continue

        for tag in ("name", "files", "read_first", "action", "verify", "acceptance_criteria", "done"):
            value = tag_value(task_body, tag)
            if not value:
                errors.append(f"{rel}: task #{index} missing <{tag}>.")
            elif has_placeholder(value):
                warnings.append(f"{rel}: task #{index} <{tag}> still contains template placeholders.")

        criteria = tag_value(task_body, "acceptance_criteria")
        if criteria and not re.search(r"^\s*[-*]\s+\S", criteria, flags=re.MULTILINE):
            warnings.append(f"{rel}: task #{index} acceptance_criteria should contain bullet checks.")


def validate(project_path: Path) -> int:
    planning_dir = project_path / ".planning"
    errors: List[str] = []
    warnings: List[str] = []

    if not planning_dir.exists():
        print(f"ERROR: .planning directory not found at {planning_dir}")
        return STATUS_ERRORS

    plan_files = find_plan_files(planning_dir)
    if not plan_files:
        warnings.append("No PLAN.md files found.")

    for plan_path in plan_files:
        validate_plan(plan_path, project_path, errors, warnings)
    validate_schedule(plan_files, planning_dir, errors)

    print("Plan Validation Results")
    print("=" * 50)
    print(f"Plans checked: {len(plan_files)}")

    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for warning in warnings:
            print(f"  - {warning}")

    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for error in errors:
            print(f"  - {error}")
        return STATUS_ERRORS

    print("\nPlan validation passed.")
    return STATUS_WARNINGS if warnings else STATUS_OK


def main() -> None:
    project_path = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    sys.exit(validate(project_path))


if __name__ == "__main__":
    main()
