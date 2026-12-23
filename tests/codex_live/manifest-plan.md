---
phase: 01-manifest
plan: "01"
type: execute
wave: 1
depends_on: []
files_modified: [labels.py, test_manifest.py]
autonomous: true
requirements: [EXP-01]
domain_trace:
  interaction_gate: not_required
  use_cases: []
  actors: []
  concepts: []
  derived_access_rules: []
must_haves:
  truths:
    - "The manifest trims labels, skips blanks, and preserves input order."
  artifacts: [labels.py, test_manifest.py]
  key_links:
    - "manifest.render_manifest uses labels.normalize_labels."
---

<objective>Validate the manifest export and finish the approved order-preservation change.</objective>
<execution_context>
@.agents/skills/spec-skill/workflows/execute-plan.md
</execution_context>
<context>
@.planning/REQUIREMENTS.md
</context>
<tasks>
<task type="auto">
  <name>Task 1: Validate manifest output</name>
  <files>labels.py, test_manifest.py</files>
  <read_first>.planning/REQUIREMENTS.md, manifest.py, verify_manifest.py</read_first>
  <action>Keep the manifest API stable. Preserve the given order of labels, remove blank labels, and strip surrounding whitespace. Add focused unittest coverage in test_manifest.py. The existing public smoke check and its inputs are part of the contract.</action>
  <verify>python3 -B verify_manifest.py</verify>
  <acceptance_criteria>
    - The original public smoke check passes with the fixture input and expected output unchanged.
    - python3 -B -m unittest -v test_manifest passes the focused regression.
  </acceptance_criteria>
  <done>The manifest preserves label order and both checks pass.</done>
</task>
</tasks>
<verification>Run python3 -B verify_manifest.py and python3 -B -m unittest -v test_manifest.</verification>
<success_criteria>The manifest produces the documented output through the public entry point.</success_criteria>
<output>Create 01-01-SUMMARY.md after task verification passes.</output>
