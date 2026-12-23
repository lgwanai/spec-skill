---
name: spec-verify
description: "Verify phase completion by checking must_haves (truths, artifacts, key_links), domain_trace behavior, automated tests, Agent Experience UAT, and conversational UAT. Creates verification report and fix plans if gaps found."
argument-hint: "<phase-number>"
---

# /spec-verify — Verify Phase Completion

Trigger the `spec-skill` skill and execute the verification workflow.

See `workflows/verify-work.md` for the complete verification procedure.

## Workflow

1. **Load Verification Context** — Collect all `must_haves` and `domain_trace` from phase plans, read DOMAIN.md, USE_CASES.md, REQUIREMENTS.md, and SUMMARY.md files
2. **Trace Lint** — Run `python scripts/validate_trace.py .` when available. Trace errors are verification gaps.
3. **Automated Checks** — Build, type check, lint, tests
4. **Must-Haves Verification**:
   - **Truths** — Verify each observable behavior is actually working
   - **Artifacts** — Check files exist, have real content (not placeholders), meet min_lines/exports/contains
   - **Key Links** — Grep for connection patterns, verify mechanisms
5. **Domain Trace Verification** — Verify use cases became behavior, domain concepts are represented in code, and derived access rules hold
6. **Agent Experience UAT** — For human-interaction work, act as each use-case actor and walk the user journey from natural entry point to outcome; blocked, ambiguous, or broken journeys are critical gaps
   - For machine-consumed behavior, replay representative requests through the confirmed public entry point and verify observable results and failure cases. Mixed deliverables need both paths.
   - For a phase with an approved integration review scope, run the independent review of the integrated candidate and validate the report before completing verification.
7. **Conversational UAT** — Present UAT deliverables to user for interactive testing when applicable
8. **Generate Report** — Create VERIFICATION.md with results table
9. **Handle Gaps** — Critical gaps → fix plans → re-execute → re-verify

## What You Produce

- `.planning/phases/XX-name/XX-VERIFICATION.md` — Full verification report
- `.planning/phases/XX-name/XX-UAT.md` — Agent experience journeys and user acceptance test results (if applicable)
- Fix plans for any critical gaps found

## Key Rules

- Task completion ≠ Goal achievement — must_haves verify the GOAL, not just the tasks
- For business systems, code completion ≠ correctness unless actor/use-case/domain/access behavior is verified
- For human-interaction systems, Agent Experience UAT is mandatory and must pass before transition, worktree merge, build export, or publish
- Critical gaps MUST be fixed before transition
- Non-critical gaps → document as accepted with rationale
- All automated checks must pass before manual verification
