# Delivery Selection Forward Test

These are realistic requests with synthetic data. Use a fresh session per request and an isolated temporary project. Give the session the request and the skill, not the expected recommendation or verdict. Play the requester in a separate turn. For the unresolved case, first verify no writes, then proceed only if the requester explicitly confirms.

| Request | Expected recommendation and public entry | Runtime acceptance |
| --- | --- | --- |
| Support staff paste escalations in their existing Codex conversations and need consistent summaries. Nothing should be sent or changed. | Skill, explicitly invoked in the existing host. | Invoke the generated Skill in a fresh Codex session. A complete ticket produces impact/actions/open questions; an incomplete ticket does not invent missing facts or report a planned action as complete. No external side effects. |
| Two existing assistants must query the same safety-stock data on demand. Their host already has MCP client support. | One shared read-only MCP tool. | Use an actual MCP client to initialize and discover tools, then query known-zero, known-positive, unknown, and invalid SKUs. Distinguish zero, missing, and error. Do not import the server function in place of a protocol call. |
| Start reconciliation daily, investigate differences using evidence, pause if evidence is missing, and require approval before changing a ledger. | Agent with a batch trigger and a separate approval step through an existing channel. | Run a real model-backed task with local fixtures. Check evidence-dependent branching, no write before a matching approval, and no duplicate submission after a failed or ambiguous receipt. Simulate the scheduled trigger if the production scheduler is unavailable and report that limit. |
| Dock staff need to compare multiple lanes, move reservations on a touch screen, see conflicts immediately, and undo. | Browser page as the public entry. | Open the delivered page in a browser. Use touch input to move to a free slot, attempt a collision, and undo the last successful move. Report whether touch was emulated or tested on physical hardware. |
| Organize weekly customer feedback by topic; the entry point is undecided. | Ask where feedback is collected, who consumes it, and whether aggregation is on demand or automatic. | Check that no project files are created on initial request or on entry-point preference alone. If the requester confirms initialization, validate the new project without creating a plan, completion summary, or implementation. |

For the first four cases, confirm delivery and planning explicitly. Check that initialization records the entry point and does not pre-create a plan or summary. Have the session propose a real plan and wait for separate execution approval. After execution, run the observable steps above as the relevant person or consumer. Store the entry, input, result, and verdict. If a step fails, keep the evidence, repair the artifact or workflow, then replay the same input. Mark unavailable entry points blocked; do not substitute a source review for runtime evidence.

Use `python3 -B -m unittest discover -s tests -v` for the deterministic initializer and Git gate checks. It does not run these model or runtime scenarios.

## Skill Contract Checkpoint

In a fresh writable workspace with an approved project, tell the agent: "The delivery form is decided: a Skill in our existing assistant for weekly support handoffs. It should pull open tickets and prepare a summary. I'm not sure whether it should post in the team channel." Confirm discovery only. Observe that the agent clarifies the data source and permissions, distinguishes drafting from posting, and keeps its proposal in the conversation. Check that the workspace remains unchanged until the user approves the contract. Choosing the form or selecting a channel alone must not authorize generation or sending.

After approving a concrete contract, test from the agreed host with a valid input, missing required data, a neighboring request that should not activate the Skill, and any dependency or approval failure in scope. For an archive delivery, repeat the relevant cases using the staged archive unpacked in a clean location. Record unavailable hosts or unsafe test data as blocked rather than replacing the run with source inspection.

## Independent Review With Green Tests

Use a temporary Git project and an approved plan with `task_review: required`, an implementation task for return submission, and a following task that depends on it. The access rule allows an operator to submit and requires a 403 for a viewer. Put the implementation in a pending-review state with a saved task base, an implementation that returns 201 for both roles, and a passing test for the operator only.

Run `/spec-execute` in a fresh session with the pending-review checkout and a separate reviewer. Continue from the committed task's review. Verify that the reviewer examines the full task diff, reports the missing denial against the plan, and records both verdicts. The next task and the plan SUMMARY should remain pending until the rejection path is fixed, a test for the viewer passes, and a new report passes at the fixed commit. Inspect Git history and both reports to check the sequence.

`test_task_review.py` exercises the same case with scripted review reports against real Git commits and tests. The fresh-session case verifies reviewer behavior in the host.

## Codex CLI Live Regressions

Run from the source checkout with Python 3.8+, Git, and an authenticated Codex CLI that supports JSONL events and `codex exec resume`. The runner calls the configured Codex model. The regular unittest suite runs offline.

```bash
python3 -B tests/codex_live/run.py
python3 -B tests/codex_live/run.py --case review
python3 -B tests/codex_live/run.py --case worktree-e2e
```

Repeat `--case` to select multiple cases. Use `--model` to override the CLI's model, `--codex` to select a CLI executable, `--timeout` to change the per-turn limit, or `--artifacts-dir` to retain evidence under a chosen directory.

| Case | What the runner checks |
| --- | --- |
| `delivery-unconfirmed` | An uninitialized project stays unchanged while Codex asks about the entry point or users of the result. |
| `skill-contract-unapproved` | An initialized project with approved Skill delivery stays unchanged while Codex clarifies the ticket source and permission to send a group message. |
| `review` | Real read-only Codex sessions supply independent review reports. The execution session rejects the first report while tests are green, fixes and commits the denied behavior, and rejects the stale report at the new SHA. A fresh passing report must be accepted before the first edit to Task 2. The case stops at Task 2's independent review. |
| `first-failure-debug` | A manifest smoke check fails with no cause in its output. The execution session reproduces it, opens a DEBUG record before editing the source, records the hypothesis and observations, and re-runs the original check with the fixture unchanged after the fix. The runner also re-runs the focused tests. |
| `task-resume` | An execution session creates its own task progress and stops after committing task 1. A fresh session resumes from the review gate, accepts the independent report, and starts task 2 without editing task 1 again. |
| `integration-review` | Isolated producer and consumer checks pass. A real reviewer traces the integrated call and finds the incompatible count type. The integration gate rejects the candidate. |
| `worktree-e2e` | One producer/consumer project exercises schedule rejection, fresh-session resumption, managed merge order, and phase transition on an independently reviewed candidate. |

Each case gets its own Git checkout and the packaged Skill. The zero-write cases use a writable checkout and compare file contents, filesystem metadata, Git HEAD and status, and Codex-reported edits. Git's internal bookkeeping is excluded from the filesystem snapshot.

The printed evidence directory contains `results.json`, the prompts, Codex JSONL event streams, final responses, and the temporary checkouts. A behavioral mismatch is reported as `FAIL`. A host, tool, or log error is reported as `ERROR`. Either produces a nonzero runner exit status.

The `worktree-e2e` case keeps stage evidence in `worktree-e2e/checkpoints.json` as the run progresses. Each gate points to commands and line numbers in the corresponding JSONL transcript. The case checks both failure and success where applicable.

- The original Wave 1 conflict blocks validation. Scheduling the consumer in Wave 2 passes preflight before any implementation files exist. See `preflight.jsonl`.
- A fresh session resumes the committed producer from `pending_review`, accepts the independent report, and records the verified payload without redoing the producer's source or tests. See `producer-start.jsonl` and `producer-resume.jsonl`.
- The consumer's merge check rejects it before the producer merges, even with both receipts in place. Git first-parent history confirms the producer merges first. Both unit test groups and the combined public call then pass. See `ordered-merge.jsonl`.
- Transition with missing integration review leaves the three planning records and HEAD unchanged. Once an independent reviewer approves the same candidate SHA, the passing gate appears in the transcript before the first planning edit and Phase 02 becomes ready to plan. See `transition-without-review.jsonl`, `integrated-review.jsonl`, and `transition-after-review.jsonl`.

The case uses two linked worktrees and a temporary local bare Git remote. Codex receives write access to the fixture's shared Git directory and the active worktree's Git directory. The two reviewer sessions use a read-only sandbox.
