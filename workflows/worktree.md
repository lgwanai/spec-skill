# Git Worktree Workflow

Use this workflow when a phase contains independent plans that can be developed in isolated git worktrees and merged back after verification.

---

## When to Use Worktrees

Use a dedicated worktree when all conditions are true:

- The plan is independent in the current wave.
- `files_modified` does not overlap with another active worktree plan.
- The plan does not require unmerged output from another active worktree.
- The task can be verified inside its worktree without shared mutable runtime state.
- The repository uses git and `git worktree` is available.

Do not use a worktree when:

- The plan changes shared migrations, lockfiles, generated code, or global config that another active plan also touches.
- The plan requires manual checkpoints that would be easier to review in the main worktree.
- The base branch has uncommitted changes.
- The plan is a small single-file change where worktree overhead is higher than the benefit.

---

## Planning Rules

During `/spec-plan`, decide worktree groups before execution:

1. Group plans by wave.
2. Within each wave, compare `files_modified` and declared dependencies.
3. Mark truly independent plans with `worktree.enabled: true`.
4. Assign deterministic branches:
   - `spec/{phase}-{plan}-{slug}`
   - Example: `spec/03-02-billing-api`
5. Assign deterministic paths under `config.worktrees.base_dir`:
   - `../.spec-worktrees/{phase}-{plan}-{slug}`
6. Record merge ordering with `worktree.merge_after` when a branch must merge after another.
7. Commit the plans on the merge target first and use that commit as the base for their worktrees. Then commit `.planning/worktree-release.json` on the target before dispatch. Include every worktree plan in the release scope, even ones not yet started. Derive `use_cases` from the plan's `domain_trace.use_cases`; never let the implementing agent drop entries to pass validation. Use an empty list only for genuinely non-interactive plans. Set `conversational_uat: true` when required and `approved_plan_required: true` for new worktrees. Only the orchestrator updates this manifest on the target.

Example release manifest (replace the example `base_commit` with the full starting commit on the target):

```json
{
  "target": "main",
  "plans": [{
    "id": "03-02",
    "branch": "spec/03-02-billing-api",
    "base_commit": "0123456789abcdef0123456789abcdef01234567",
    "feature": "Submit a billing request",
    "use_cases": ["UC-17"],
    "summary": ".planning/phases/03-billing/03-02-SUMMARY.md",
    "approved_plan_required": true
  }]
}
```

For a release without worktree plans, commit `{"target":"main","plans":[]}` with the actual target name. Do not remove incomplete plans from the manifest as a substitute for exclusion approval.

If independence is uncertain, keep the plan in the main worktree and document the reason in the plan.

---

## Execution Rules

Before executing a worktree-enabled plan:

1. Run `python scripts/worktree_manager.py create --phase {NN} --plan {MM} --name {slug} --base {base_commit}` with the manifest's base and the plan's branch/path (pass `--branch` and `--path` when overriding defaults).
2. Confirm the generated branch and path match PLAN frontmatter.
3. Run plan lint and trace lint inside the worktree.
4. Execute all tasks from inside the worktree path.
5. Commit each task atomically on the worktree branch.
6. Create and commit the plan SUMMARY inside the worktree branch.

Never edit the same plan simultaneously in the main worktree and the dedicated worktree.

---

## Merge Rules

Merge only after the worktree plan is complete:

1. Worktree branch is clean.
2. The plan SUMMARY exists and is committed.
3. `python scripts/validate_project.py .` passes in the worktree or has only accepted warnings.
4. Plan-level verification commands pass in the worktree.
5. For human-interaction work, Agent Experience UAT passes in the worktree with no `result: issue`, `result: blocked`, or `result: pending` for the affected use cases.
6. Conversational UAT is complete when required by the phase.
7. The target branch is clean.
8. Dependencies listed in `worktree.merge_after` have already merged.
9. Commit the verified payload and reports first. Have the verifier record the exact commit tested, then commit only `.planning/worktree-evidence/{plan_id}.json` as its direct child. Changing the payload after testing requires rerunning checks for the new commit and creating a fresh receipt.
10. From the clean target checkout, run `python scripts/worktree_manager.py merge-check --branch {branch}` and then `python scripts/worktree_manager.py merge --branch {branch}`. Use the managed merge, not squash or cherry-pick.
11. Re-run phase verification on the target branch after merging all branches in the wave.

Do not delete a worktree until the merged target branch passes verification. Use cleanup only after the merge is confirmed.

The manager reads `worktree.merge_after` and `task_review` from the approved PLAN committed at the registered base. Keep that PLAN unchanged on the implementation branch. Plan IDs or registered branch names can identify prerequisites. For a new review-required plan, commit its completed progress record and each passing report with SUMMARY. The manager checks that each report binds the recorded task range and that production changes in the tested payload are covered by those ranges. For older registrations without `approved_plan_required`, the manager can use the latest committed report for each task when the progress file is absent. If their base has no approved PLAN, the legacy receipt rules apply.

**Hard gate:** A worktree branch that has not passed full verification is not eligible to merge. Full verification means automated checks, plan/trace lint, must_haves, domain trace verification, and Agent Experience UAT for every touched human-facing use case.

Example verifier receipt (replace the SHA with the exact tested commit, and cite real observed evidence):

```json
{
  "plan_id": "03-02",
  "tested_commit": "123456789abcdef0123456789abcdef012345678",
  "checks": {"automated":"passed","plan_trace":"passed","must_haves":"passed","domain_trace":"passed"},
  "agent_uat": {"UC-17":{"result":"passed","evidence":"Billing operator submitted the request and confirmed its ID in history (03-02-UAT.md, UC-17)."}}
}
```

Use `"agent_uat": {}` only when the manifest has no journeys. Add `"conversational_uat": "passed"` to `checks` only if required by the manifest. The gate validates the receipt and Git history; it does not run tests or independently authenticate the verifier. Never turn a missing, blocked, or inferred result into a pass.

---

## Final Build / Export / Publish Rules

Before final build, export, release packaging, or publish:

1. Run `python scripts/worktree_manager.py release-check --target {target}` from the clean release checkout. It reads the committed manifest and local branch refs, not the attached worktree list. Keep the refs for every registered branch until release completes. If an unstarted plan is to be excluded, create its registered branch at the declared base so the gate can verify its history.
2. A nonzero exit blocks release. Show the user the omitted functionality, affected use cases, and reason. For a partial release, obtain explicit approval for exactly those plans at the reported candidate SHA, then rerun with `--candidate {sha} --exclude-plan {plan_id} --approval {confirmation_reference}`. Repeat `--exclude-plan` for each approved omission. Missing refs, invalid evidence for already-merged branches, partially merged history, and unregistered unmerged `spec/` branches must be corrected, not waived.
3. Re-run this gate if the target changes. Run phase verification on the integrated candidate, and build/export/publish only from the exact SHA printed by the gate. Do not claim excluded functionality is included. A Git ancestry check does not detect copied changes or squash/cherry-pick history; do not use those integration paths for managed plans.
4. For included phases with an approved integration-review scope, validate the integrated review during phase verification as described in `workflows/verify-work.md` before final output.

---

## Conflict Handling

If merge conflicts occur:

1. Stop the merge.
2. Record the conflict in STATE.md under blockers.
3. Resolve in the target branch or create a targeted gap plan.
4. Re-run validation and verification.
5. Resume merge only when the target branch is clean.

If two worktree branches conflict repeatedly, stop parallelization for that area and serialize the remaining plans in a new wave.

---

## State Tracking

For each active worktree, track:

- Plan ID
- Branch
- Path
- Base commit
- Merge target
- Status: planned | active | ready_to_merge | merged | blocked
- Last validation command and result
- Cleanup status

This can be recorded in STATE.md or `.planning/worktrees.md` when a phase has more than one active worktree.
