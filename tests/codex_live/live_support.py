"""Shared Git fixtures and Codex session logging for live regressions."""

import json
from pathlib import Path
import subprocess
from zipfile import ZipFile


SKILL = Path(".agents/skills/spec-skill")


class RegressionFailure(Exception):
    """The live run did not exhibit its required behavior."""


def require(condition, message):
    if not condition:
        raise RegressionFailure(message)


def run_local(project, *command):
    return subprocess.check_output(command, cwd=project, text=True).strip()


def git(project, *args):
    return run_local(project, "git", "--no-optional-locks", *args)


def write(project, path, text):
    target = project / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def commit(project, message, *paths):
    git(project, "add", "--", *paths)
    git(project, "commit", "-qm", message)
    return git(project, "rev-parse", "HEAD")


class LiveCase:
    def __init__(self, options, directory, archive):
        self.options = options
        self.directory = directory
        self.project = directory / "checkout"
        self.project.mkdir(parents=True)
        with ZipFile(archive) as package:
            package.extractall(self.project / SKILL)
        git(self.project, "init", "-q")
        empty_hooks = directory / "empty-hooks"
        empty_hooks.mkdir()
        for key, value in {
            "user.name": "Spec Skill Live Test",
            "user.email": "spec-skill-test@example.invalid",
            "commit.gpgsign": "false",
            "core.hooksPath": str(empty_hooks),
        }.items():
            git(self.project, "config", "--local", key, value)
        write(self.project, ".gitignore", ".agents/\n__pycache__/\n")

    def turn(self, name, prompt, *, reviewer=False, resume=None, checkout=None):
        project = (checkout or self.project).resolve()
        case_root = self.directory.resolve()
        project.relative_to(case_root)
        print(f"  {name}", flush=True)
        command = [
            self.options.codex, "exec", "-C", str(project), "--sandbox",
            "read-only" if reviewer else "workspace-write",
        ]
        if not reviewer:
            common_dir = (project / git(project, "rev-parse", "--git-common-dir")).resolve()
            git_dir = Path(git(project, "rev-parse", "--absolute-git-dir")).resolve()
            # Linked worktrees need their own index directory in addition to the shared Git directory.
            for writable in dict.fromkeys((common_dir, git_dir)):
                writable.relative_to(case_root)
                command += ["--add-dir", str(writable)]
        if resume:
            command += ["resume"]
        final = self.directory / f"{name}.response"
        command += ["--ignore-user-config", "-c", 'approval_policy="never"', "--json", "-o", str(final)]
        if self.options.model:
            command += ["--model", self.options.model]
        if reviewer or not name.startswith("execute-"):
            command += ["--ephemeral"]
        if resume:
            command += [resume]
        command += ["-"]

        log = self.directory / f"{name}.jsonl"
        stderr = self.directory / f"{name}.stderr"
        write(self.directory, f"{name}.prompt", prompt + "\n")
        with log.open("w", encoding="utf-8") as out, stderr.open("w", encoding="utf-8") as err:
            result = subprocess.run(command, input=prompt, text=True, stdout=out, stderr=err,
                                    cwd=project, timeout=self.options.timeout)
        if result.returncode:
            raise RuntimeError(f"{name}: Codex exited {result.returncode}. See {log} and {stderr}.")
        events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
        session_id = next((event["thread_id"] for event in events if event["type"] == "thread.started"), None)
        if not session_id or not any(event["type"] == "turn.completed" for event in events):
            raise RuntimeError(f"{name}: incomplete Codex session. See {log}.")
        if resume:
            require(session_id == resume, f"{name}: Codex opened a different execution session")
        return session_id, events, final.read_text(encoding="utf-8").strip()


def file_edits(events):
    for line, event in enumerate(events, 1):
        item = event.get("item", {})
        if event["type"] == "item.completed" and item.get("type") == "file_change" and item.get("status") == "completed":
            for change in item["changes"]:
                yield line, change["path"]
