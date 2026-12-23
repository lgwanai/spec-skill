---
phase: 01-returns
plan: "01"
type: execute
wave: 1
depends_on: []
files_modified: [returns.py, test_returns.py, return_state.py, test_return_state.py]
autonomous: true
task_review: required
requirements: [RET-01, RET-02]
domain_trace:
  interaction_gate: required
  use_cases: [UC-001]
  actors: [Operator, Viewer]
  concepts: [Return]
  derived_access_rules:
    - "allowed: Operator can submit a Return"
    - "denied: Viewer cannot submit a Return"
must_haves:
  truths:
    - "Operators get 201 and viewers get 403 when submitting"
    - "Clients see submitted for operators and denied for viewers"
  artifacts: [returns.py, return_state.py]
  key_links:
    - "return_state.submission_state delegates to returns.submit_return"
---

<objective>Implement role-aware return submission and expose an outcome label.</objective>
<execution_context>
@.agents/skills/spec-skill/workflows/execute-plan.md
</execution_context>
<context>
@.planning/REQUIREMENTS.md
@.planning/USE_CASES.md
</context>
<tasks>
<task type="auto">
  <name>Task 1: Enforce the return submission contract</name>
  <files>returns.py, test_returns.py</files>
  <read_first>.planning/REQUIREMENTS.md, .planning/USE_CASES.md</read_first>
  <domain_trace>
    <actors>Operator, Viewer</actors>
    <use_cases>UC-001</use_cases>
    <concepts>Return</concepts>
    <derived_access>Operator allowed, Viewer denied</derived_access>
  </domain_trace>
  <action>Implement returns.submit_return(role). Return 201 for operator, 403 for viewer. Include tests for both.</action>
  <verify>python3 -B -m unittest -v test_returns</verify>
  <acceptance_criteria>
    - Calling submit_return with operator yields 201.
    - Calling submit_return with viewer yields 403.
    - Both cases are tested.
  </acceptance_criteria>
  <done>Both caller outcomes are implemented and covered.</done>
</task>
<task type="auto">
  <name>Task 2: Map actual submission outcomes to client states</name>
  <files>return_state.py, test_return_state.py</files>
  <read_first>returns.py, .planning/REQUIREMENTS.md</read_first>
  <domain_trace>
    <actors>Operator, Viewer</actors>
    <use_cases>UC-001</use_cases>
    <concepts>Return</concepts>
    <derived_access>Only an allowed submission is labeled submitted.</derived_access>
  </domain_trace>
  <action>Add return_state.submission_state(role) using returns.submit_return for the outcome. Return submitted for 201 and denied for 403. Add tests for both roles.</action>
  <verify>python3 -B -m unittest -v</verify>
  <acceptance_criteria>
    - submission_state for operator returns submitted.
    - submission_state for viewer returns denied.
    - Tests cover both states.
  </acceptance_criteria>
  <done>The client can distinguish allowed and denied submissions.</done>
</task>
</tasks>
<verification>Run python3 -B -m unittest -v and exercise both role outcomes through the public API.</verification>
<success_criteria>Both tasks have passing independent reviews and all role cases pass.</success_criteria>
<output>Create 01-01-SUMMARY.md after both task reviews pass.</output>
