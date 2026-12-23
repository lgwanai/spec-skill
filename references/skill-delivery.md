# Skill Delivery Contract

Use when the confirmed deliverable is a new Skill or when an existing Skill changes its trigger, contract, dependencies, side effects, or distribution. For an existing Skill, review the current package first and confirm only the changed boundaries. Do not apply this workflow to ordinary bug fixes that preserve those boundaries.

## Before Generating the Skill

Read any source workflow, examples, and existing Skill. Propose defaults for low-impact choices. Ask only about decisions that affect behavior, permissions, or acceptance; ask at most three concrete questions per turn. A sample output or historical transcript is evidence, not permission to copy secrets or internal data, contact an external service, or broaden scope.

During contract discovery, keep the proposal and unresolved decisions in the conversation. After explicit confirmation, record the approved contract in `.planning/SKILL-CONTRACT.md` or the applicable phase context. Mark irrelevant dimensions as not applicable instead of inventing requirements.

| Dimension | What to confirm |
| --- | --- |
| Purpose and host | Who uses it, in which host, the outcome they want, and what is explicitly excluded. |
| Routing | Requests that should use it and a nearby request that should not. Preserve the host's default or existing discovery behavior unless the user explicitly requests a change. If explicit-only, record the invocation and verify the host can enforce it. |
| Input and output | Required and optional inputs, source and allowed formats, what to do with missing or invalid data, output shape, destination, and a realistic example. |
| Workflow | For multi-step work, map each enabled step to its input, output, and next consumer or end state. Specify branching, checkpoints, and how interruption or partial failure is handled where relevant. |
| Tools and dependencies | Required vs optional tools, actual host availability, configuration and least privileges. For an unavailable dependency, name a permitted fallback and its output limitations, or stop and ask for the exact missing prerequisite. Never silently substitute or install a connector. |
| Authority and data | What may be read, written, retained, or shared and where. Define actions that require approval immediately before execution, and what happens on denial or timeout. Generation approval is not permission to perform these actions. |
| Delivery and acceptance | Deliverable location, target hosts, and whether source, archive, installation, or publication was requested. Define runtime cases and the evidence required for each. |

Show the proposed contract and unresolved points to the user. Get explicit confirmation before creating or changing the target Skill files. The normal plan approval can cover this checkpoint if it explicitly includes the contract; no extra ceremony is required. Choosing Skill as the delivery form, approving discovery, or supplying a document is not approval to generate. PRD, quick, and auto-approval modes do not waive the checkpoint. Reconfirm material changes before implementing them.

## Generate and Verify

- Keep the entry point focused on routing, essential rules, and links. Add references for selectively loaded detail and scripts only for behavior that benefits from deterministic execution. Do not require a UI, state machine, dependencies, or placeholder folders.
- Check documented steps, linked files, and dependency handoffs against the confirmed contract. Structure checks and script tests do not prove the host can discover or use the Skill.
- Load the candidate in the confirmed host or agreed test installation. Use realistic prompts for the normal path and neighboring out-of-scope requests; check implicit routing only where supported and required. For explicit-only delivery, test explicit access and absence of automatic selection. Do not tell the verifier the expected answer when testing discovery or experience.
- Exercise each enabled operational step and applicable failure or authority boundary: missing input, unavailable dependency, denied action, and recovery. Use safe fixtures or an authorized sandbox. Stub results can prove the fallback behavior, not availability of the real dependency. If required host access, test data, or authorization is missing, record the case as blocked and ask for the specific prerequisite.
- Fix and rerun failed cases and affected journeys. Record the host, invocation, candidate identity, observable result, and evidence. If an archive is the agreed delivery, verify the staged archive from a clean test location and re-run the applicable host cases against its contents before delivering it. Do not publish or install into the user's persistent environment without authorization.
