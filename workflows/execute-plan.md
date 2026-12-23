# Execute Plan Workflow

Step-by-step workflow for executing a phase plan. This document guides the AI through plan execution with verification and state updates.

---

## Close-Out Invariant

For each executed plan, the only complete close-out order is:
`task commit(s) → required task reviews passed → SUMMARY commit → STATE/ROADMAP update`.

Resume a partially executed plan before starting another plan. If a task has committed changes and an outstanding required review, resume the review or fix loop first. Finalize SUMMARY only after all task gates pass.

---

## Pre-Execution

### 1. Load Context
- Read `.planning/STATE.md` for current position
- Read `.planning/PROJECT.md` for project context
- Read `.planning/DOMAIN.md` and `.planning/USE_CASES.md` when they exist
- Read `.planning/REQUIREMENTS.md` for requirement-to-use-case traceability
- Read the phase's `PLAN.md` file
- Read any dependency SUMMARY files referenced in the plan's `<context>` section
- For Git plans, run `python3 "$skill_root/scripts/task_progress.py" status "$plan_file"` before resuming. Use the absolute installed skill path and the approved PLAN path. Resume the earliest unfinished implementation task. Skip completed implementation tasks after confirming their recorded commits are in the current history. Continue to honor intervening PLAN checkpoints.
- Plans already in progress without a progress file may still resume from their existing handoff and Git history. Managed plans that require task review must provide complete progress evidence at merge.

**If the plan contains an `<interfaces>` block:** These are pre-extracted type definitions and contracts. Use them directly — do NOT re-read the source files to discover types. The planner already extracted what you need.

### 2. Validate Readiness
- [ ] STATE.md shows correct phase and plan
- [ ] All dependency plans have completed SUMMARY files
- [ ] Plan has `requirements` in frontmatter
- [ ] Plan has `must_haves` defined in frontmatter
- [ ] Run the installed skill's `validate_plan.py` and `validate_trace.py` against the target project before code edits. Check the wave and dependency results even if only one wave is requested.
- [ ] For human-interaction plans, plan has `domain_trace.interaction_gate: required`
- [ ] For human-interaction plans, `domain_trace.use_cases`, `domain_trace.actors`, and `domain_trace.concepts` are not empty
- [ ] For human-interaction plans, `domain_trace.derived_access_rules` is present when roles perform different operations on the same concept
- [ ] No unresolved blocker prevents the next action for this plan
- [ ] If task commits exist without a committed SUMMARY.md, use the handoff, review reports, debug records, and Git history to resume at the first incomplete task or gate
- [ ] If `worktree.enabled: true`, the worktree branch/path exists or can be created from a clean base branch
- [ ] If `task_review: required`, confirm a Git HEAD, the skill's review checker and template, and an independent reviewer are available before implementing. Use a fresh reviewer agent where the host supports and permits it, or a human who did not implement the task. Pause for review if neither is available.

**Domain-trace hard gate:** If a plan implements UI/app/CLI/business behavior but lacks actor/use-case/concept trace, STOP before editing code. Revise the plan or ask for clarification. Do not generate generic CRUD, generic screens, or broad role systems to fill the gap.

**Skill generation hard gate:** For a new Skill or a material Skill change, check the user-approved contract and host acceptance cases in `references/skill-delivery.md` before editing target files. Stop if a material boundary was not confirmed; approval to initialize or plan does not authorize generation.

### 2a. Prepare Worktree (if enabled)

If the plan frontmatter has `worktree.enabled: true`:

1. Read `workflows/worktree.md`.
2. Confirm no active plan modifies the same `files_modified` paths.
3. Confirm the target has the committed release manifest and the registered base. Create the worktree if it does not exist:
   ```bash
   python scripts/worktree_manager.py create --phase {phase} --plan {plan} --name {slug} --base {base_commit}
   ```
4. Run all subsequent task commands from the worktree path.
5. Keep SUMMARY.md and STATE.md updates on the worktree branch until merge.
6. Do not merge the branch until full verification and `merge-check` pass.

### 3. Check for User Setup
- Review plan's `user_setup` frontmatter field
- If user_setup has entries:
  - Generate `{phase}-USER-SETUP.md` with checklist
  - Present to user BEFORE executing
  - Wait for user confirmation that setup is complete

---

## Execution

### 4. Execute Tasks Sequentially

For each `<task>` in the plan:

**Step 1: Read First**
- Read all files listed in `<read_first>`
- Read all files listed in `<files>` that will be modified
- For human-interaction tasks, read the task's `<domain_trace>` and the matching entries in DOMAIN.md, USE_CASES.md, and REQUIREMENTS.md
- Understand current state before making changes
- For a new Git plan, run `task_progress.py start "$plan_file" N` before the first task edit. Use the same installed script path for every call and the task's one-based position in the PLAN (including checkpoints in the count). If status is `active`, reuse the recorded base and inspect existing work before editing again.
- For an implementation task with `task_review: required`, record the full `git rev-parse HEAD` as its base before the first edit. Keep that base through every review round.
- **MANDATORY gate:** If the task has a `<read_first>` field, you MUST read every listed file BEFORE making any edits. This is not optional. Do not skip files because you "already know" what's in them — read them. The read_first files establish ground truth for the task.

**Step 2: Implement**
- Follow the `<action>` instructions precisely
- Use concrete values specified in the action
- Write tests first if this is a TDD plan (type: tdd)
- For human-interaction/business work, translate the domain trace into real code:
  - Domain concepts become data models, types, schemas, services, commands, components, or state names that match existing project conventions.
  - Use cases become end-to-end behavior across UI/CLI/API/service/data as appropriate.
  - Actor names and outcomes guide screen states, API contracts, command behavior, validation, and copy where relevant.
  - Derived access rules become concrete checks or intentionally absent affordances. Allowed operations must work; denied operations must be blocked, hidden, or unavailable; unconfirmed operations must not be silently implemented.
  - Tests must prove at least the primary allowed path and any derived denied path that protects data or behavior.
- If implementing the action would require inventing a new role, concept, or access rule not present in DOMAIN.md/USE_CASES.md, STOP and update the planning artifacts before continuing.

**TDD commit format (for `type: tdd` plans — RED-GREEN-REFACTOR):**
- RED: Write failing test(s), run (MUST fail), commit: `test({phase}-{plan}): add failing test for [feature]`
- GREEN: Write minimal implementation, run (MUST pass), commit: `feat({phase}-{plan}): implement [feature]`
- REFACTOR: Clean up, tests MUST still pass, commit: `refactor({phase}-{plan}): clean up [feature]`

Errors: RED doesn't fail → inspect the test and existing behavior. An unexpected GREEN or REFACTOR failure goes through [Error Recovery](#error-recovery).

**Step 3: Verify**
- Run the `<verify>` command or check
- Route a failed command, build, test, or acceptance check through [Error Recovery](#error-recovery) before editing a fix.
- **HARD GATE — acceptance_criteria verification:** After completing each task, if it has `<acceptance_criteria>`, you MUST run a verification loop before proceeding:
  1. For each criterion: execute the grep, file check, or CLI command that proves it passes
  2. Log each result as PASS or FAIL with the command output
  3. If any criterion fails, investigate or fix according to Error Recovery. Re-run the original failed scenario and then all criteria.
  4. Repeat until all criteria pass — you are BLOCKED from starting the next task until this gate clears
  5. If a criterion cannot be satisfied after 2 fix attempts, log it as a deviation with reason — do NOT silently skip it
- This is not advisory. A task with failing acceptance criteria is an incomplete task.
- **HARD GATE — domain trace verification:** For each human-interaction task:
  1. Confirm every referenced actor/use case/concept appears in the modified code, tests, routes, commands, or UI flow as appropriate.
  2. Confirm allowed operations from derived access rules are implemented.
  3. Confirm denied operations are blocked, hidden, absent, or validated against.
  4. Confirm unconfirmed operations are not silently implemented or exposed.
  5. Confirm at least one automated or manual check proves the use-case outcome.
  6. If any item fails, follow Error Recovery before starting the next task.

**Step 4: Commit**
- Commit with message: `type({phase}-{plan}): {task description}`
- Use conventional commit types: feat, fix, refactor, test, docs
- Each task gets its own atomic commit
- Do NOT squash multiple tasks into one commit

**Pre-commit hook failure handling:** If a commit is BLOCKED by a hook:
1. The `git commit` command fails with hook error output
2. Read the error — it tells you exactly which hook and what failed
3. Fix the issue (type error, lint violation, secret leak, etc.)
4. `git add` the fixed files
5. Retry the commit
6. Budget 1-2 retry cycles per commit

Do NOT use `--no-verify` by default — let hooks run so issues surface at the introducing commit.

For a tracked task, run `task_progress.py complete "$plan_file" N` after verification and commit if review is off. If review is required, run `task_progress.py ready "$plan_file" N` instead so the next session starts at the review gate. A `pending_review` task resumes at review without repeating implementation. A `verify_again` task has a different HEAD or uncommitted implementation changes. Inspect the changes and rerun verification before recording the verified commit with `ready`.

#### Step 4a: Independent Review (when required)

Apply this step to every implementation task in a PLAN with `task_review: required`, including TDD tasks. Checkpoints use Step 5. If the setting is absent or `off`, continue directly to Step 5.

1. After task verification and commits, resolve the current HEAD as the review candidate. Use the full diff from the original task base to that candidate (`git diff "$task_base" "$task_head"`). Give the reviewer the approved task instructions, acceptance criteria, relevant domain/access rules, changed files and full diff, and observed test results. The reviewer may inspect relevant unchanged code and tests. If the task needed no edits, the reviewer examines the existing behavior at that commit.
2. Ask the reviewer to assess **spec compliance** and **code quality** separately. For compliance, check each promised behavior, including allowed and denied paths, against code and observable evidence. For quality, inspect correctness, failure handling, regressions, and test coverage. The reviewer returns a completed [task review template](../templates/task-review.json) with both verdicts and evidence. The implementer may record the response verbatim but cannot supply or override its verdicts.
3. Save each round beside the PLAN as `NN-MM-TASK-N-REVIEW-R.json`. Use the PLAN filename's `NN-MM` ID, the task's one-based position among all `<task>` blocks, and round numbers starting at 1. From the target checkout, pass the recorded base and live HEAD to the skill's [review checker](../scripts/check_task_review.py). In this example, `skill_root` is the absolute path to the installed skill, and `report`, `plan_id`, `task_number`, and `task_base` refer to the current task:

   ```bash
   python3 "$skill_root/scripts/check_task_review.py" "$report" \
     --plan "$plan_id" --task "$task_number" \
     --base "$task_base" --head "$(git rev-parse HEAD)"
   ```

4. Advance only when the checker exits zero and the reviewer independently produced the report. A missing, stale, or unverified report, either failing verdict, or any blocking finding leaves the task incomplete. For a blocking finding, fix within the approved scope, re-run Step 3, commit the fix, and request a new review at the new HEAD. Include prior findings and the full original-base-to-new-HEAD range so the reviewer can verify the fixes and flag newly introduced gaps. Keep prior reports. Advisory findings may be recorded for follow-up.
   For a tracked task, call `task_progress.py ready "$plan_file" N` after each verified fix commit, then `task_progress.py complete "$plan_file" N --report "$report"` once review passes. This verifies the exact current HEAD again before marking completion.
5. If the reviewer is unavailable or fixes cannot proceed under the deviation rules, record the blocked task in `STATE.md` and the existing handoff, including the base, current HEAD, report path if available, and next action. Resume at the outstanding review or fix. Leave subsequent tasks and plan close-out pending.

#### Step 5: Handle Checkpoints
- If task is type `checkpoint:*`:
  - Pause execution
  - Present checkpoint details to user
  - Wait for user response (explicit approval or decision)
  - Resume only after user responds

### Authentication Gates

Auth errors during execution are NOT failures — they're expected interaction points.

**Indicators:** "Not authenticated", "Unauthorized", 401/403, "Please run {tool} login", "Set {ENV_VAR}"

**Protocol:**
1. Recognize auth gate (not a bug)
2. STOP task execution
3. Create a `checkpoint:human-action` with exact auth steps
4. Wait for user to authenticate
5. Verify credentials work
6. Retry original task
7. Continue normally

Document auth gates in Summary under "Authentication Gates", not as deviations.

### Deviation Rules

Deviations from the plan are normal — handle via these rules:
- **Rules 1-3** (bugs, missing critical items, blockers): auto-fix, test, verify, track as deviations
- **Rule 4** (architectural changes): STOP, present decision to user, await approval
- **Scope boundary:** do not auto-fix pre-existing issues unrelated to current task
- **Fix attempt limit:** max 3 retries per deviation before escalating
- **Priority:** Rule 4 (STOP) > Rules 1-3 (auto) > unsure → Rule 4

---

## Post-Execution

### 5. Create Summary
After all tasks complete:
- Create `.planning/phases/{phase}/{phase}-{plan}-SUMMARY.md`
- Follow the SUMMARY template structure
- Document:
  - Accomplishments (substantive one-liner)
  - Performance metrics (duration, files modified)
  - Task commits with hashes
  - For each required task review, the final passing report path, reviewed SHA, both verdicts, and any advisory findings
  - Files created/modified
  - Decisions made
  - Deviations from plan
  - Issues encountered
  - Authentication gates (if any)
  - User setup status (if applicable)
  - Next phase readiness

**Critical ordering — write and commit SUMMARY.md as one atomic block.** Do NOT emit narrative output between the Write tool call and the commit tool call. Truncation at this boundary is a known failure mode.

Commit the progress record, required review reports, and resolved debug records with SUMMARY, separately from task implementation commits. Stage task files by path so records and handoff changes stay out of later task diffs.

**Self-Check mechanism:** After writing SUMMARY.md, verify before committing:
- Verify key-files.created exist on disk with `[ -f path ]`
- Check `git log --oneline --all --grep="{phase}-{plan}"` returns at least 1 commit
- Re-run ALL `<acceptance_criteria>` from every task — if any fail, fix before finalizing SUMMARY
- Re-run domain-trace checks for human-interaction plans — actor/use-case/concept/access behavior must still match the plan
- Re-run the plan-level `<verification>` commands — log results in SUMMARY
- Route new verification failures through Error Recovery and link resolved debug records from SUMMARY.
- For `task_review: required`, confirm every implementation task has passed its review. If close-out changes task code or tests, repeat verification and review for that correction before committing SUMMARY.
- Append `## Self-Check: PASSED` or `## Self-Check: FAILED` to SUMMARY

### 6. Update STATE.md
- Update current position (phase, plan, status)
- Note new decisions in accumulated context
- Update performance metrics
- Add any blockers or concerns
- Update progress bar
- Record last activity timestamp

### 7. Update PROJECT.md (if needed)
- Move completed requirements to Validated
- Add new Key Decisions if any
- Update "What This Is" if product evolved

### 8. Worktree Merge Close-Out (if enabled)

For worktree-enabled plans, plan completion means the branch is ready to merge, not that the target branch already contains the work:

1. Ensure the worktree branch is clean.
2. Ensure SUMMARY.md is committed on the worktree branch.
3. Run validation in the worktree.
4. Run all automated tests/build/lint/type checks required by the plan.
5. For human-interaction work, run Agent Experience UAT as the affected actor and fix/retest every blocked, ambiguous, or broken journey until it passes.
6. Ensure `*-VERIFICATION.md` and `*-UAT.md` show no unresolved gaps, pending tests, blocked journeys, or issue journeys.
7. Commit the tested payload and its reports, then add the verifier receipt as a separate evidence-only commit as specified in `workflows/worktree.md`. Run `python scripts/worktree_manager.py merge-check --branch {branch}` from the target worktree.
8. Merge only after all checks pass:
   ```bash
   python scripts/worktree_manager.py merge --branch {branch}
   ```
9. Re-run phase verification on the target branch after all worktree branches in the wave are merged.
10. Cleanup worktree paths only after target branch verification succeeds.

---

## Verification Rules

### Auto-verification (no user needed)
- Build passes: `npm run build` or equivalent
- Type check passes: `tsc --noEmit` or equivalent
- Lint passes: `npm run lint` or equivalent
- Tests pass: `npm test` or equivalent

### Must-Haves Verification
After all plans in a phase complete:
- Verify `truths`: Each observable behavior is actually working
- For human-interaction plans, every truth must be checked against its actor, use case, domain concept, and outcome
- Verify `artifacts`: Files exist with real content (not placeholders)
  - Check `min_lines` if specified
  - Check `exports` if specified
  - Check `contains` if specified
- Verify `key_links`: Connections exist and match patterns
  - Grep for `pattern` in the source file
  - Verify the `via` mechanism is present

### Domain Trace Verification
For every plan with `domain_trace.interaction_gate: required`:
- Verify the code implements each referenced use case as behavior, not just files or labels
- Verify domain concepts are represented consistently in data shape, state, API/CLI contracts, UI components, and tests
- Verify derived access rules: allowed role-operation pairs succeed; denied role-operation pairs fail, are hidden, or are unavailable; unconfirmed role-operation pairs are not silently implemented
- Verify no broad, unrequested role/permission framework was introduced without a use-case source
- Record evidence in SUMMARY and VERIFICATION

### Gap Handling
- Gaps found → Create fix plans
- Fix plans execute → Re-verify
- Cycle repeats until all must_haves pass

---

## Error Recovery

### On the First Failure

Read the failing command or scenario, its inputs, and the observed output. An expected TDD RED or successful denial test is a planned result. Use the authentication checkpoint for credential or authorization prerequisites. When the initial evidence directly identifies the cause, apply the scoped fix and re-run the failed scenario and required checks.

For the first unexpected failure with an unknown cause, reproduce it from the same entry point with the same inputs and relevant setup before editing the implementation. Existing evidence from a matching repeat can establish reproduction. If reproduction is blocked or intermittent, record the evidence and keep verification open while investigating. When the failure reproduces, start the investigation immediately.

### Investigate a Reproducible Failure

1. Open or resume a file from [DEBUG.md](../templates/DEBUG.md) at `.planning/debug/<slug>.md`, using a stable slug for the plan, task, and failure, such as `01-01-task-1-output-order`. In **Symptoms**, record the exact command or public steps, relevant inputs and setup, expected outcome, and observed output and status. Capture the first failure and its matching reproduction.
   For a tracked task, link the active record with `task_progress.py diagnose "$plan_file" N --debug "$debug_file"`. On resume, the `investigating` status points to that record.
2. In **Current Focus**, write one falsifiable hypothesis, a minimal check, and the expected observation if the hypothesis holds. Run the check before editing production code. Append the hypothesis, observed result, and conclusion to **Evidence**. Put disproved hypotheses in **Eliminated** and investigate one change at a time. Use the [debugging principles](../references/debugger-philosophy.md) and [hypothesis-driven investigation](../references/thinking-models-debug.md#2-hypothesis-driven-investigation) when the cause remains unclear.
3. Once the evidence identifies the cause, record it under **Resolution** and make the smallest approved fix. When feasible, add a focused regression test for the failure and observe it fail before the fix. An existing test that reproduces the same behavior is sufficient.
4. Re-run the original command or public scenario with the same inputs and relevant setup. Record the command or steps, observed output, and result in **Resolution**, then run the task's other required checks. A failed replay returns the record to investigation and leaves the task incomplete. Resolve the record once verification passes, observing any explicit human-verification checkpoint in the plan.
5. If blocked or interrupted, add the debug path and next action to the existing state or handoff. Resume the investigation from its recorded evidence. Apply the existing deviation scope and retry limits to attempted fixes.

### If Context Window Fills
1. Finish the current task if feasible, including its required review
2. Create `.continue-here.md` with current position. For a pending review, include the task base, current HEAD, and latest report path if available. For an open investigation, include its debug record and next check.
3. Update STATE.md with session continuity info
4. Pause and resume in fresh context
