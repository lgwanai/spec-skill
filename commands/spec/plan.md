---
name: spec-plan
description: "Research and create an executable PLAN.md for a specific phase. Runs discovery questions, research, and generates atomic task plans with XML structure. Supports PRD-driven planning (--prd), vertical MVP mode (--mvp), and gap-closure mode (--gaps)."
argument-hint: "<phase-number> [--prd <file>] [--mvp] [--gaps]"
---

# /spec-plan — Plan a Phase

Trigger the `spec-skill` skill and execute the phase planning workflow.

## Flags

- `--prd <file>` — PRD-driven mode. Read requirements from the given PRD/acceptance-criteria file instead of running the interactive Discuss step. Parse the file's requirements into `CONTEXT.md` automatically and skip questioning entirely. Use when requirements are already locked externally.
- `--mvp` — Organize by end-to-end outcome from the confirmed entry point, using only the layers the deliverable needs. On Phase 1 of a new project, emit `SKELETON.md` for the smallest runnable path to a real outcome. Can be persisted via `**Mode:** mvp` in ROADMAP.md.
- `--gaps` — Gap-closure mode. Read `VERIFICATION.md` and extract the recorded gaps (failed verifications, missing must-haves). Generate a targeted fix plan that closes each gap, skipping fresh research. Use after `/spec-verify` surfaces gaps.

`--prd` and `--gaps` are mutually exclusive (both supply requirements from a file instead of the conversation). `--mvp` may combine with either.

## Workflow

1. **Load Context** — Read PROJECT.md, DOMAIN.md, USE_CASES.md, ROADMAP.md, STATE.md, and prior phase summaries. In `--prd` mode, also read the PRD file and parse its requirements into `CONTEXT.md`. In `--gaps` mode, read `VERIFICATION.md` and extract the gap list.
2. **Discuss (BLOCKING)** — Ask phase-specific clarifying questions about scope, constraints, interfaces, and acceptance criteria. Use `references/questioning.md` for patterns. **Skip in `--prd` and `--gaps` modes** — requirements come from the file, not the conversation.
   - Skipping general discussion does not waive delivery confirmation. Follow `PROJECT.md`; if a new or changed product surface is needed, confirm it using `references/delivery-selection.md` before writing plans. Do not infer a UI from an unspecified PRD or gap.
   - For new Skills or material Skill changes, include the proposed contract and host acceptance cases from `references/skill-delivery.md` in the plan review. Wait for explicit approval of both before generating the Skill.
3. **Interaction Gate Check** — If this phase introduces or changes human interaction, roles, ownership, or operations on domain concepts, update DOMAIN.md/USE_CASES.md before creating PLAN.md. If this phase only implements already-modeled behavior, preserve the trace and continue. If this phase is implementation-only, note that no use-case update is required.
4. **Research** — Investigate implementation approaches, libraries, and patterns for this phase. **Skip in `--gaps` mode** — the gap list already scopes the work.
5. **Create PLAN.md** — Generate the executable plan following `templates/PLAN.md`:
   - Must_haves (truths, artifacts, key_links) for goal-backward verification
   - `domain_trace` for human-interaction plans: interaction_gate, use_cases, actors, concepts, derived_access_rules
   - XML task structure with `<read_first>`, `<acceptance_criteria>`, concrete values
   - Task-level `<domain_trace>` for each business/human-interaction task
   - Wave assignment for parallel execution
   - Optional `task_review: required` for plans whose tasks warrant independent review, such as permission, public interface, or shared dependency changes
   - For an approved whole-phase review, record the baseline in `INTEGRATION-REVIEW-SCOPE.json` before implementation, as described in `workflows/verify-work.md`
   - User_setup for external services
   - Worktree metadata for independent, non-overlapping plans when `worktrees.enabled` is true
   - **`--mvp`:** trace each slice from the confirmed entry point to its observable outcome, e.g. host prompt to Skill response or MCP client call to tool result. On Phase 1 of a new project, also write `SKELETON.md`.
   - **`--gaps`:** one task per recorded gap, each with acceptance criteria derived from the corresponding failed verification
6. **Plan Lint and Preflight** — Run the installed skill's `validate_plan.py` against the target project when `.planning/` exists locally. Fix structural errors, missing or cyclic dependencies, and same-wave conflicts before review. For plans sharing a public API, schema, migration, or other contract, compare producer and consumer assumptions and record their shared contract IDs in `interfaces_changed` and `interfaces_used`. If one plan needs another's changed behavior, add the dependency and schedule it in a later wave.
7. **Trace Lint** — Run `python scripts/validate_trace.py .` when `.planning/` exists locally. Fix any trace errors before review.
8. **Review (BLOCKING)** — Present full plan, **STOP and WAIT** for user confirmation

## What You Produce

- `.planning/phases/XX-name/XX-CONTEXT.md` — Discovery decisions (or PRD-parsed requirements in `--prd` mode)
- `.planning/phases/XX-name/XX-RESEARCH.md` — Technical research (omitted in `--gaps` mode)
- `.planning/phases/XX-name/XX-YY-PLAN.md` — Executable implementation plan
- `.planning/phases/XX-name/SKELETON.md` — Walking Skeleton spec (only in `--mvp` on Phase 1 of a new project)

## Key Rules

- 2-3 tasks per plan, ~50% context max
- Prefer vertical slices over horizontal layers (default in `--mvp`, encouraged otherwise)
- Every task must have grep-verifiable acceptance criteria
- Reference prior SUMMARYs only when genuinely needed (not reflexive chaining)
- For worktree plans, only set `worktree.enabled: true` when dependencies and `files_modified` do not overlap with another active worktree plan
- External services → declare in `user_setup` frontmatter
- In `--gaps` mode, every task must trace back to a named gap in `VERIFICATION.md`
- For human-facing phase work, plan tasks must preserve the role/use-case/domain trace instead of collapsing everything into generic "user" behavior
- Derive access checks from use cases. Do not add broad RBAC/permission abstractions unless the use-case matrix requires them
- Every generated implementation task for a business system must say how the use case reaches code: entity/data shape, service/API/CLI/UI behavior, derived access check, and test/UAT evidence
- `domain_trace.derived_access_rules` entries must start with `allowed:`, `denied:`, or `unconfirmed:`
