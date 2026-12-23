---
name: spec-execute
description: "Execute all plans for a phase in waves. Runs tasks with atomic commits, domain_trace enforcement for human-interaction plans, verification after each task, and generates SUMMARY.md. Supports wave filtering, gap-only, and interactive modes."
argument-hint: "<phase-number> [--wave N] [--gaps-only] [--interactive]"
---

# /spec-execute — Execute a Phase

Trigger the `spec-skill` skill and execute the phase execution workflow.

See `workflows/execute-plan.md` for the complete execution procedure.

## Optional Flags

Flags are documentation-only — not automatically active. A flag is active **only when its literal token appears in `$ARGUMENTS`**. If a documented flag is absent from `$ARGUMENTS`, treat it as inactive. Do not infer a flag is active just because it is documented here or mentioned inside a plan file.

- `--wave N` — Execute only Wave `N` in the phase. Use for pacing, quota management, or staged rollout. Phase verification/completion still only happens when no incomplete plans remain after the selected wave finishes.
- `--gaps-only` — Execute only gap-closure plans (plans with `gap_closure: true` in frontmatter). Use after `/spec-verify` creates fix plans.
- `--interactive` — Execute plans sequentially inline with user checkpoints between every task. Lower token usage, pair-programming style. Best for small phases, bug fixes, and verification gaps. (spec-skill is self-contained and runs inline by default; this flag makes the between-task checkpoints explicit rather than only at `checkpoint:*` tasks.)

**Active flags are derived from `$ARGUMENTS`:**

- `--wave N` is active only if the literal `--wave` token is present in `$ARGUMENTS`
- `--gaps-only` is active only if the literal `--gaps-only` token is present in `$ARGUMENTS`
- `--interactive` is active only if the literal `--interactive` token is present in `$ARGUMENTS`
- If none of these tokens appear, run the standard full-phase execution with no flag-specific filtering

## Workflow

1. **Pre-Execution** — Follow `workflows/execute-plan.md`. Load context and verify that the current plan was approved for execution; invoking the command, enabling `yolo`, or filtering by wave does not replace approval. Run plan and trace validators when available and check user_setup and domain_trace.
2. **Filter Plans** *(if flags active)*:
   - `--wave N` → select only plans with `wave: N`
   - `--gaps-only` → select only plans with `gap_closure: true` in frontmatter
3. **Execute in Waves** — Group plans by `wave` number. Within a wave, plans are independent and run in flexible order; waves execute sequentially. `--wave N` runs only that wave. If a plan has `worktree.enabled: true`, create/use the declared worktree before executing that plan.
4. **Per-Task** — Read first → apply domain_trace to code generation when applicable → implement → verify acceptance criteria and domain trace → atomic commit. When the approved PLAN sets `task_review: required`, implementation tasks then follow the [independent review step](../../workflows/execute-plan.md#step-4a-independent-review-when-required). Progress requires a passing spec and code review at the reviewed commit. Fix blocking findings, verify, commit, and request a fresh review before advancing. In `--interactive`, pause for a user checkpoint between every task.
5. **Checkpoints** — Pause at `checkpoint:*` tasks (and between tasks in `--interactive`), present to user, resume on approval
6. **Post-Execution** — Create SUMMARY.md, update STATE.md, update PROJECT.md if needed. Phase verification/completion only fires when no incomplete plans remain.

## Wave Execution Pattern

```
WAVE 1:   Plan 01, Plan 02     # Independent, no overlap
WAVE 2:   Plan 03, Plan 04     # Depend on wave 1
WAVE 3:   Plan 05              # Depends on plans 03+04

--wave 2      → only Plans 03, 04 (phase not marked complete)
--gaps-only   → only plans with gap_closure: true
--interactive → checkpoints between every task
```

## What You Produce

- Code changes with atomic commits per task
- Worktree branches for isolated plans when enabled
- `.planning/phases/XX-name/XX-YY-SUMMARY.md` — Post-execution summary with frontmatter

## Key Rules

- Build/test must pass after each task before committing
- Trace lint must pass before code edits for human-interaction plans
- Human-interaction plans must implement actor/use-case/domain behavior in code, not just planning docs
- Derived access rules must be enforced by code behavior, hidden/absent affordances, validation, guards, or tests as appropriate
- Do NOT proceed past a failing verification
- At the first unexplained, reproducible failure, [investigate with DEBUG.md](../../workflows/execute-plan.md#investigate-a-reproducible-failure) before editing a fix. Re-run the original scenario after repair.
- Context window filling → create `.continue-here.md` with the current task and any outstanding review or fix
- `--wave N` does not mark the phase complete if other waves remain incomplete
- `--gaps-only` is the natural pairing with `/spec-verify` fix plans
- Worktree branches must pass merge-check and verification before merging back to the target branch
