# Delivery Selection

Use before initializing a project or introducing a new delivery surface. Analyze the outcome before choosing a form. "Build a tool/system/feature" is not a request for a new app.

1. Identify who triggers or consumes the result (person, assistant, external service, or scheduler), where they already work, the expected output or side effect, and any approval, data, runtime, or distribution constraints that change the choice. Ask only about unresolved decisions.
2. Compare the viable forms below, including reuse of an existing channel. Recommend the smallest delivery that meets the outcome and operational constraints. Present the recommendation, why it fits, one meaningful alternative if viable, and what is explicitly not included. Do not add a UI to make a headless solution look complete.
3. Ask the user or designated decision-maker to confirm the form, entry point, and boundary. An explicit instruction that already covers those choices is confirmation; restate it without asking the same question. Silence, a suggested default, a draft PRD, and auto-approval mode are not confirmation. Until resolved, continue read-only discovery only; do not create project files, choose a framework, scaffold, or implement. Record the confirmed decision in `PROJECT.md` when initializing. Reconfirm material changes; inherit it for in-scope maintenance, without blocking unrelated bug fixes in existing projects.

| Form | Choose when | Verify through |
| --- | --- | --- |
| Skill | An existing assistant should apply reusable instructions, examples, or a workflow when asked | Invoke in the intended host with realistic and out-of-scope requests; check routing, result, and whether it asks at the right time |
| MCP server | A compatible client needs a reusable callable tool or access to a resource across workflows | Connect from the intended client; discover and call/read the public surface with expected, invalid, and unauthorized inputs where applicable |
| Agent | Work needs multi-step orchestration, decisions over changing inputs, or independent execution with declared bounds | Trigger a representative run; check outcome, approval boundaries, failures, and stop or recovery behavior |
| CLI, script, or scheduled job | The operation has stable inputs and can run on demand or by schedule without adaptive judgment | Use the documented command or trigger; check output, exit status or job result, and any side effects |
| API, integration, or library | Existing software owns the experience and needs a stable callable contract | Use a representative consumer and verify the contract, results, and failure behavior |
| Existing or new visual interface | Direct visual editing, inspection, or multi-user review is central and an existing surface is insufficient | Run the actor's actual journey through that interface |
| Non-software artifact | A document, report, or other artifact satisfies the need without a runtime | Verify the recipient can open and use the artifact for the intended decision or task |

Combine forms only when each solves a separate confirmed need. Example: a Skill guides invoice reconciliation in the existing assistant; add an MCP server only if the assistant needs a new reusable invoice tool. A dedicated dashboard is not implied.

Determine human participation separately. A Skill used by a person in chat, or an Agent that asks for approval, still requires Agent Experience UAT for those journeys. For a machine-only deliverable, replay representative consumer scenarios at the public contract; do not invent a persona, UI, or human UAT to test it.

When Skill is the confirmed form, continue with [Skill Delivery Contract](skill-delivery.md) before generating its files.
