---
name: spec-worktree
description: "Manage git worktrees for independent spec plans. Creates isolated branches/worktree paths, reports status, runs merge readiness checks, and merges verified branches back to the target branch."
argument-hint: "[list | create | status | merge-check | merge | release-check | cleanup] [options]"
---

# /spec-worktree — Worktree Management

Trigger the `spec-skill` skill and manage git worktrees for independent plan execution.

See `workflows/worktree.md` for the full planning, execution, and merge workflow.

## Subcommands

```
/spec-worktree list
/spec-worktree create --phase 03 --plan 02 --name billing-api
/spec-worktree status
/spec-worktree merge-check --branch spec/03-02-billing-api
/spec-worktree merge --branch spec/03-02-billing-api
/spec-worktree release-check --target main
/spec-worktree cleanup --path ../.spec-worktrees/03-02-billing-api --force
```

## Workflow

1. **Plan Isolation** — During `/spec-plan`, mark independent plans with `worktree.enabled: true`, branch, path, and merge target.
2. **Create Worktree** — Commit the release manifest on the target, then use `python scripts/worktree_manager.py create ... --base {base_commit}`.
3. **Execute in Worktree** — Run `/spec-execute` from the worktree path for the assigned plan only.
4. **Verify in Worktree** — Run plan checks, trace checks, tests, build, and SUMMARY close-out inside the worktree.
5. **Merge Check** — Run `merge-check` from the target branch. It requires committed, passing per-plan evidence tied to the exact tested payload.
6. **Merge** — Merge only clean, fully verified branches into a clean target branch.
7. **Release Check** — Before build/export/publish, require a passing `release-check`. It checks manifest entries even without attached worktrees. Warn about omitted features and get explicit approval before rerunning with exclusions pinned to the candidate commit.
8. **Cleanup** — Remove worktree paths only after target branch verification passes.

## Key Rules

- Do not create worktrees for plans with overlapping `files_modified`.
- Do not merge a branch without a committed SUMMARY.md for its plan.
- Do not merge a branch with pending/issue/blocked Agent Experience UAT or verification gaps.
- Do not merge into a dirty target branch.
- Do not delete a worktree before target branch verification succeeds.
- Do not build/export/publish while implying unmerged worktree functionality is included.
- Serialize plans after repeated conflicts instead of continuing parallel execution.
