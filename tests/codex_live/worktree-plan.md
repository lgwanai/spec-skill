---
phase: 01-count
plan: "{number}"
type: execute
wave: 1
depends_on: {depends_on}
files_modified: [{component}.py, test_{component}.py]
{interfaces_field}: [CountPayload.v1]
autonomous: true
task_review: {task_review}
requirements: [{requirement}]
worktree:
  enabled: true
  branch: "{branch}"
  path: "../{component}-tree"
  merge_target: "main"
  merge_after: {depends_on}
domain_trace:
  interaction_gate: not_required
  use_cases: []
  actors: []
  concepts: []
  derived_access_rules: []
must_haves:
  truths:
    - "{objective}"
  artifacts: [{component}.py, test_{component}.py]
  key_links: []
---
<objective>{objective}</objective>
<execution_context>
@.agents/skills/spec-skill/workflows/execute-plan.md
@.agents/skills/spec-skill/workflows/worktree.md
</execution_context>
<context>
@.planning/REQUIREMENTS.md
@.planning/PROJECT.md
</context>
<tasks>
<task type="auto">
  <name>Implement {component}</name>
  <files>{component}.py, test_{component}.py</files>
  <read_first>.planning/REQUIREMENTS.md, .planning/PROJECT.md</read_first>
  <action>{action}</action>
  <verify>{verify}</verify>
  <acceptance_criteria>
    - The scoped public callable meets {requirement}.
    - {verify} passes.
  </acceptance_criteria>
  <done>Contract is implemented and the required tests pass.</done>
</task>
</tasks>
<verification>{verify}</verification>
<success_criteria>{objective}</success_criteria>
<output>Write the plan SUMMARY and worktree verification evidence after required checks.</output>
