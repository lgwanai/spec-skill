# Phase Plan Template

Template for `.planning/phases/XX-name/{phase}-{plan}-PLAN.md` - executable phase plans optimized for parallel execution.

**Naming:** Use `{phase}-{plan}-PLAN.md` format (e.g., `01-02-PLAN.md` for Phase 1, Plan 2)

---

## File Template

```markdown
---
phase: XX-name
plan: NN
type: execute
wave: N                     # Execution wave (1, 2, 3...). Pre-computed at plan time.
depends_on: []              # Plan IDs this plan requires (e.g., ["01-01"]).
files_modified: []          # Files this plan modifies.
interfaces_changed: []      # Shared contract names changed or introduced by this plan.
interfaces_used: []         # Shared contract names this plan depends on.
autonomous: true            # false if plan has checkpoints requiring user interaction
task_review: off            # off | required (independent review for each implementation task)
requirements: []            # REQUIRED — Requirement IDs from ROADMAP this plan addresses. MUST NOT be empty.
user_setup: []              # Human-required setup AI cannot automate (external services, API keys, etc.)
worktree:                   # Optional isolation for independent plans.
  enabled: false            # true when this plan should execute in a dedicated git worktree.
  branch: ""                # Branch name, e.g. spec/01-02-auth-ui.
  path: ""                  # Worktree path, e.g. ../.spec-worktrees/01-02-auth-ui.
  merge_target: ""          # Target branch, empty means current branch at merge time.
  merge_after: []           # Plan IDs or branch names that must merge first.
domain_trace:               # Always an object. Empty arrays are allowed only when interaction_gate is not_required.
  interaction_gate: "not_required"   # required | not_required
  use_cases: []             # Use case IDs from USE_CASES.md this plan implements.
  actors: []                # Roles whose behavior is changed by this plan.
  concepts: []              # Domain concepts/modules/entities touched by this plan.
  derived_access_rules: []  # Derived access rules with status: allowed | denied | unconfirmed.

# Goal-backward verification (derived during planning, verified after execution)
must_haves:
  truths: []                # Observable behaviors that must be true for goal achievement
  artifacts: []             # Files that must exist with real implementation
  key_links: []             # Critical connections between artifacts
---

<objective>
[What this plan accomplishes]

Purpose: [Why this matters for the project]
Output: [What artifacts will be created]
</objective>

<execution_context>
@workflows/execute-plan.md
@templates/SUMMARY.md
[If plan contains checkpoint tasks (type="checkpoint:*"), add:]
@references/checkpoints.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/DOMAIN.md
@.planning/USE_CASES.md
@.planning/REQUIREMENTS.md
@.planning/ROADMAP.md
@.planning/STATE.md

# Only reference prior plan SUMMARYs if genuinely needed:
# - This plan uses types/exports from prior plan
# - Prior plan made decision that affects this plan
# Do NOT reflexively chain: Plan 02 refs 01, Plan 03 refs 02...

[Relevant source files:]
@src/path/to/relevant.ts
</context>

<tasks>

<task type="auto">
  <name>Task 1: [Action-oriented name]</name>
  <domain_trace>
    <actors>[Roles affected, or N/A]</actors>
    <use_cases>[UC-___ IDs, or N/A]</use_cases>
    <concepts>[Domain concepts/modules/entities, or N/A]</concepts>
    <derived_access>[Allowed, denied, and unconfirmed role-operation pairs, or empty for implementation-only work]</derived_access>
  </domain_trace>
  <files>path/to/file.ext, another/file.ext</files>
  <read_first>path/to/reference.ext, path/to/source-of-truth.ext</read_first>
  <action>[Specific implementation - what to do, how to do it, what to avoid and WHY. For human-interaction/business work, translate the domain trace into concrete code: data/entity shape, UI/CLI operations, API/service behavior, derived access checks, tests, and error states. Include CONCRETE values: exact identifiers, parameters, expected outputs, file paths, command arguments. Never say "align X with Y" without specifying the exact target state.]</action>
  <verify>[Command or check to prove it worked]</verify>
  <acceptance_criteria>
    - [Grep-verifiable condition: "file.ext contains 'exact string'"]
    - [Measurable condition: "output.ext uses 'expected-value', NOT 'wrong-value'"]
    - [For business work: evidence that actor/use-case/concept/access behavior is implemented, not just scaffolded]
  </acceptance_criteria>
  <done>[Measurable acceptance criteria]</done>
</task>

<task type="auto">
  <name>Task 2: [Action-oriented name]</name>
  <files>path/to/file.ext</files>
  <read_first>path/to/reference.ext</read_first>
  <action>[Specific implementation with concrete values]</action>
  <verify>[Command or check]</verify>
  <acceptance_criteria>
    - [Grep-verifiable condition]
  </acceptance_criteria>
  <done>[Acceptance criteria]</done>
</task>

<!-- Checkpoint tasks for user interaction -->
<task type="checkpoint:decision" gate="blocking">
  <decision>[What needs deciding]</decision>
  <context>[Why this decision matters]</context>
  <options>
    <option id="option-a"><name>[Name]</name><pros>[Benefits]</pros><cons>[Tradeoffs]</cons></option>
    <option id="option-b"><name>[Name]</name><pros>[Benefits]</pros><cons>[Tradeoffs]</cons></option>
  </options>
  <resume-signal>Select: option-a or option-b</resume-signal>
</task>

<task type="checkpoint:human-verify" gate="blocking">
  <what-built>[What was built] - server running at [URL]</what-built>
  <how-to-verify>Visit [URL] and verify: [visual checks only, NO CLI commands]</how-to-verify>
  <resume-signal>Type "approved" or describe issues</resume-signal>
</task>

</tasks>

<verification>
Before declaring plan complete:
- [ ] [Specific test command]
- [ ] [Build/type check passes]
- [ ] [Behavior verification]
- [ ] [For human-interaction plans: actor/use-case/domain trace is implemented in code and tests]
- [ ] [For derived access rules: allowed operations work; denied operations are blocked/absent; unconfirmed operations are not silently implemented]
</verification>

<success_criteria>

- All tasks completed
- All verification checks pass
- No errors or warnings introduced
- [Plan-specific criteria]
</success_criteria>

<output>
After completion, create `.planning/phases/XX-name/{phase}-{plan}-SUMMARY.md`
</output>
```

---

## Frontmatter Fields

| Field | Required | Purpose |
|-------|----------|---------|
| `phase` | Yes | Phase identifier (e.g., `01-foundation`) |
| `plan` | Yes | Plan number within phase (e.g., `01`, `02`) |
| `type` | Yes | `execute` for standard plans, `tdd` for TDD plans |
| `wave` | Yes | Execution wave number (1, 2, 3...). Pre-computed at plan time. |
| `depends_on` | Yes | Array of plan IDs this plan requires. |
| `files_modified` | Yes | Files this plan touches. |
| `interfaces_changed`, `interfaces_used` | No | Shared contract IDs for wave preflight, such as `returns.submit_return:v1`. Use the same ID wherever the plans interact. |
| `autonomous` | Yes | `true` if no checkpoints, `false` if has checkpoints |
| `task_review` | No | `off` by default. Use `required` to review each implementation task for spec compliance and code quality before advancing. |
| `requirements` | Yes | **MUST** list requirement IDs from ROADMAP. Every roadmap requirement MUST appear in at least one plan. |
| `user_setup` | No | Array of human-required setup items (external services, API keys) |
| `worktree` | No | Optional git worktree isolation contract for independent plans. |
| `domain_trace` | Yes | Always an object. Required fields: `interaction_gate`, `use_cases`, `actors`, `concepts`, `derived_access_rules`. Arrays may be empty only when `interaction_gate: not_required`. |
| `must_haves` | Yes | Goal-backward verification criteria (see below) |

**Wave is pre-computed:** Wave numbers are assigned during plan-phase. Execute-phase reads `wave` directly from frontmatter and groups plans by wave number. No runtime dependency analysis needed.

**Worktree isolation:** When `worktree.enabled: true`, execute the plan in the declared worktree path and branch. Only use this for independent plans with no overlapping `files_modified` and no unresolved dependency on another worktree branch. Merge back through `/spec-worktree merge` after plan verification passes.

**Must-haves enable verification:** The `must_haves` field carries goal-backward requirements from planning to execution. After all plans complete, execute-phase verifies these criteria against the actual codebase.

**Domain trace drives code generation:** For business systems and any human-operated feature, `domain_trace` is not documentation. It is an implementation contract:
- Data models/entities must reflect the referenced domain concepts.
- UI/CLI/API/service flows must implement the referenced use cases.
- Tests and UAT must use the named actors and outcomes.
- Derived access rules must include explicit status: `allowed`, `denied`, or `unconfirmed`. Allowed behavior must work; denied behavior must be blocked/absent; unconfirmed behavior must not be silently implemented.
- If the code cannot express a traced concept/use case cleanly, stop and revise the plan instead of generating generic CRUD.

---

## Parallel vs Sequential

<parallel_examples>

**Wave 1 candidates (parallel):**

```yaml
# Plan 01 - User feature
wave: 1
depends_on: []
files_modified: [src/models/user.ts, src/api/users.ts]
autonomous: true

# Plan 02 - Product feature (no overlap with Plan 01)
wave: 1
depends_on: []
files_modified: [src/models/product.ts, src/api/products.ts]
autonomous: true

# Plan 03 - Order feature (no overlap)
wave: 1
depends_on: []
files_modified: [src/models/order.ts, src/api/orders.ts]
autonomous: true
```

All three run in parallel (Wave 1) - no dependencies, no file conflicts.

**Sequential (genuine dependency):**

```yaml
# Plan 01 - Auth foundation
wave: 1
depends_on: []
files_modified: [src/lib/auth.ts, src/middleware/auth.ts]
autonomous: true

# Plan 02 - Protected features (needs auth)
wave: 2
depends_on: ["01"]
files_modified: [src/features/dashboard.ts]
autonomous: true
```

Plan 02 in Wave 2 waits for Plan 01 in Wave 1 - genuine dependency on auth types/middleware.

**Checkpoint plan:**

```yaml
# Plan 03 - UI with verification
wave: 3
depends_on: ["01", "02"]
files_modified: [src/components/Dashboard.tsx]
autonomous: false  # Has checkpoint:human-verify
```

Wave 3 runs after Waves 1 and 2. Pauses at checkpoint, presents to user, resumes on approval.

</parallel_examples>

---

## Context Section

**Parallel-aware context:**

```markdown
<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/STATE.md

# Only include SUMMARY refs if genuinely needed:
# - This plan imports types from prior plan
# - Prior plan made decision affecting this plan
# - Prior plan's output is input to this plan
#
# Independent plans need NO prior SUMMARY references.
# Do NOT reflexively chain: 02 refs 01, 03 refs 02...

@src/relevant/source.ts
</context>
```

**Bad pattern (creates false dependencies):**
```markdown
<context>
@.planning/phases/03-features/03-01-SUMMARY.md  # Just because it's earlier
@.planning/phases/03-features/03-02-SUMMARY.md  # Reflexive chaining
</context>
```

---

## Scope Guidance

**Plan sizing:**
- 2-3 tasks per plan
- ~50% context usage maximum
- Complex phases: Multiple focused plans, not one large plan

**When to split:**
- Different subsystems (auth vs API vs UI)
- >3 tasks
- Risk of context overflow
- TDD candidates - separate plans

**Vertical slices preferred:**

```

**Business-system vertical slice:**

For human-operated systems, slice by use case whenever possible:

```
PREFER: Plan 01 = Parent sets word-card scope (entity + service/API + UI + tests)
        Plan 02 = Student reviews scoped cards (entity state + review flow + tests)

AVOID:  Plan 01 = All word-card tables
        Plan 02 = All word-card APIs
        Plan 03 = All word-card screens
```

This keeps actor behavior, domain model, derived access, and tests together so code generation preserves product meaning.
PREFER: Plan 01 = User (model + API + UI)
        Plan 02 = Product (model + API + UI)

AVOID:  Plan 01 = All models
        Plan 02 = All APIs
        Plan 03 = All UIs
```

---

## TDD Plans

TDD features get dedicated plans with `type: tdd`.

**Heuristic:** Can you write `expect(fn(input)).toBe(output)` before writing `fn`?
→ Yes: Create a TDD plan
→ No: Standard task in standard plan

TDD plans follow a test-first structure:
1. Write test skeleton with expected behavior
2. Verify test fails (red)
3. Implement minimal code to pass (green)
4. Refactor while tests stay green

---

## Task Types

| Type | Use For | Autonomy |
|------|---------|----------|
| `auto` | Everything AI can do independently | Fully autonomous |
| `checkpoint:human-verify` | Visual/functional verification | Pauses for user review |
| `checkpoint:decision` | Implementation choices | Pauses for user decision |
| `checkpoint:human-action` | Truly unavoidable manual steps (rare) | Pauses for user action |

**Checkpoint behavior:**
- Plan runs until checkpoint
- Agent returns with checkpoint details
- Orchestrator presents to user
- User responds
- Orchestrator resumes execution

---

## User Setup (External Services)

When a plan introduces external services requiring human configuration, declare in frontmatter:

```yaml
user_setup:
  - service: stripe
    why: "Payment processing requires API keys"
    env_vars:
      - name: STRIPE_SECRET_KEY
        source: "Stripe Dashboard → Developers → API keys → Secret key"
      - name: STRIPE_WEBHOOK_SECRET
        source: "Stripe Dashboard → Developers → Webhooks → Signing secret"
    dashboard_config:
      - task: "Create webhook endpoint"
        location: "Stripe Dashboard → Developers → Webhooks → Add endpoint"
        details: "URL: https://[your-domain]/api/webhooks/stripe"
    local_dev:
      - "stripe listen --forward-to localhost:3000/api/webhooks/stripe"
```

**The automation-first rule:** `user_setup` contains ONLY what AI literally cannot do:
- Account creation (requires human signup)
- Secret retrieval (requires dashboard access)
- Dashboard configuration (requires human in browser)

**NOT included:** Package installs, code changes, file creation, CLI commands AI can run.

**Result:** Execute-plan generates `{phase}-USER-SETUP.md` with checklist for the user.

---

## Must-Haves (Goal-Backward Verification)

The `must_haves` field defines what must be TRUE for the phase goal to be achieved. Derived during planning, verified after execution.

**Structure:**

```yaml
must_haves:
  truths:
    - "Member can see existing messages"
    - "Member can send a message"
    - "Messages persist across refresh"
  artifacts:
    - path: "src/components/Chat.tsx"
      provides: "Message list rendering"
      min_lines: 30
    - path: "src/app/api/chat/route.ts"
      provides: "Message CRUD operations"
      exports: ["GET", "POST"]
    - path: "prisma/schema.prisma"
      provides: "Message model"
      contains: "model Message"
  key_links:
    - from: "src/components/Chat.tsx"
      to: "/api/chat"
      via: "fetch in useEffect"
      pattern: "fetch.*api/chat"
    - from: "src/app/api/chat/route.ts"
      to: "prisma.message"
      via: "database query"
      pattern: "prisma\\.message\\.(find|create)"
```

**Field descriptions:**

| Field | Purpose |
|-------|---------|
| `truths` | Observable behaviors from user perspective. Each must be testable. |
| `artifacts` | Files that must exist with real implementation. |
| `artifacts[].path` | File path relative to project root. |
| `artifacts[].provides` | What this artifact delivers. |
| `artifacts[].min_lines` | Optional. Minimum lines to be considered substantive. |
| `artifacts[].exports` | Optional. Expected exports to verify. |
| `artifacts[].contains` | Optional. Pattern that must exist in file. |
| `key_links` | Critical connections between artifacts. |
| `key_links[].from` | Source artifact. |
| `key_links[].to` | Target artifact or endpoint. |
| `key_links[].via` | How they connect (description). |
| `key_links[].pattern` | Optional. Regex to verify connection exists. |

**Why this matters:**

Task completion ≠ Goal achievement. A task "create chat component" can complete by creating a placeholder. The `must_haves` field captures what must actually work, enabling verification to catch gaps before they compound.

For human-interaction systems, truths must name the actor and use-case outcome. "Cards CRUD exists" is weaker than "Parent can set the deck's review scope; Student scope-setting remains unconfirmed and is not exposed."

**Verification flow:**
1. Plan-phase derives must_haves from phase goal (goal-backward)
2. Must_haves written to PLAN.md frontmatter
3. Execute-phase runs all plans
4. Verification checks must_haves against codebase
5. Gaps found → fix plans created → execute → re-verify
6. All must_haves pass → phase complete

---

## Anti-Patterns

**Bad: Reflexive dependency chaining**
```yaml
depends_on: ["03-01"]  # Just because 01 comes before 02
```

**Bad: Horizontal layer grouping**
```
Plan 01: All models
Plan 02: All APIs (depends on 01)
Plan 03: All UIs (depends on 02)
```

**Bad: Missing autonomy flag**
```yaml
# Has checkpoint but no autonomous: false
depends_on: []
files_modified: [...]
# autonomous: ???  <- Missing!
```

**Bad: Business feature without domain trace**
```yaml
requirements: ["CARD-01"]
domain_trace:
  interaction_gate: "required"
  use_cases: []
  actors: []
  concepts: []
```

This will produce generic code because the executor has no actor, concept, or derived access contract.

**Bad: Permission-first design**
```xml
<action>Add RBAC roles parent/student/admin.</action>
```

No use case says what these roles do. Instead, derive access from role-operation pairs like "Parent can set review scope; Student can review cards."

**Bad: Vague tasks**
```xml
<task type="auto">
  <name>Set up authentication</name>
  <action>Add auth to the app</action>
</task>
```

**Bad: Missing read_first (executor modifies files it hasn't read)**
```xml
<task type="auto">
  <name>Update database config</name>
  <files>src/config/database.ts</files>
  <!-- No read_first! Executor doesn't know current state or conventions -->
  <action>Update the database config to match production settings</action>
</task>
```

**Bad: Vague acceptance criteria (not verifiable)**
```xml
<acceptance_criteria>
  - Config is properly set up
  - Database connection works correctly
</acceptance_criteria>
```

**Good: Concrete with read_first + verifiable criteria**
```xml
<task type="auto">
  <name>Update database config for connection pooling</name>
  <files>src/config/database.ts</files>
  <read_first>src/config/database.ts, .env.example, docker-compose.yml</read_first>
  <action>Add pool configuration: min=2, max=20, idleTimeoutMs=30000. Add SSL config: rejectUnauthorized=true when NODE_ENV=production. Add .env.example entry: DATABASE_POOL_MAX=20.</action>
  <acceptance_criteria>
    - database.ts contains "max: 20" and "idleTimeoutMillis: 30000"
    - database.ts contains SSL conditional on NODE_ENV
    - .env.example contains DATABASE_POOL_MAX
  </acceptance_criteria>
</task>
```

---

## Examples

**Autonomous parallel plan:**

```markdown
---
phase: 03-features
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [src/features/user/model.ts, src/features/user/api.ts, src/features/user/UserList.tsx]
autonomous: true
requirements: ["REQ-04", "REQ-05"]
user_setup: []
domain_trace:
  interaction_gate: "required"
  use_cases: ["UC-001", "UC-002"]
  actors: ["Visitor", "Member"]
  concepts: ["Account", "Session", "Profile"]
  derived_access_rules:
    - "allowed: Visitor can create Account via signup"
    - "allowed: Member can view own Profile after login"
    - "denied: Visitor cannot view member Profile before authentication"
must_haves:
  truths:
    - "Visitor can register with email and password"
    - "Member can log in and see their own profile"
    - "Visitor cannot access member profile before authentication"
  artifacts:
    - path: "src/features/user/model.ts"
      provides: "User data model"
      min_lines: 20
    - path: "src/features/user/api.ts"
      provides: "User CRUD endpoints"
      exports: ["GET", "POST", "PUT"]
  key_links:
    - from: "src/features/user/api.ts"
      to: "src/features/user/model.ts"
      via: "TypeScript import"
      pattern: "import.*User.*from.*model"
---

<objective>
Implement complete User feature as vertical slice.

Purpose: Self-contained user management that can run parallel to other features.
Output: User model, API endpoints, and UI components.
</objective>

<execution_context>
@workflows/execute-plan.md
@templates/SUMMARY.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/DOMAIN.md
@.planning/USE_CASES.md
@.planning/REQUIREMENTS.md
@.planning/ROADMAP.md
@.planning/STATE.md
</context>

<tasks>
<task type="auto">
  <name>Task 1: Create User model</name>
  <domain_trace>
    <actors>Visitor, Member</actors>
    <use_cases>UC-001, UC-002</use_cases>
    <concepts>Account, Session, Profile</concepts>
    <derived_access>allowed: Visitor can create Account; allowed: Member can view own Profile; denied: Visitor cannot view member Profile before authentication.</derived_access>
  </domain_trace>
  <files>src/features/user/model.ts</files>
  <action>Define Account, Session, and Profile types with id, email, displayName, createdAt, and owner account relationship. Export TypeScript interfaces using these domain names or established local equivalents.</action>
  <verify>tsc --noEmit passes</verify>
  <done>Account/Profile/Session types exported and usable</done>
</task>

<task type="auto">
  <name>Task 2: Create User API endpoints</name>
  <files>src/features/user/api.ts</files>
  <read_first>src/features/user/model.ts</read_first>
  <action>GET /users (list), GET /users/:id (single), POST /users (create). Use User type from model.</action>
  <verify>fetch tests pass for all endpoints</verify>
  <done>All CRUD operations work</done>
</task>
</tasks>

<verification>
- [ ] npm run build succeeds
- [ ] API endpoints respond correctly
</verification>

<success_criteria>
- All tasks completed
- User feature works end-to-end
</success_criteria>

<output>
After completion, create `.planning/phases/03-features/03-01-SUMMARY.md`
</output>
```

**Plan with checkpoint (non-autonomous):**

```markdown
---
phase: 03-features
plan: 03
type: execute
wave: 2
depends_on: ["03-01", "03-02"]
files_modified: [src/components/Dashboard.tsx]
autonomous: false
requirements: ["REQ-07"]
user_setup: []
must_haves:
  truths:
    - "Dashboard shows user stats and product listings"
    - "Dashboard is responsive on mobile"
  artifacts:
    - path: "src/components/Dashboard.tsx"
      provides: "Dashboard component"
      min_lines: 40
  key_links: []
---

<objective>
Build dashboard with visual verification.

Purpose: Integrate user and product features into unified view.
Output: Working dashboard component.
</objective>

<execution_context>
@workflows/execute-plan.md
@templates/SUMMARY.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/phases/03-features/03-01-SUMMARY.md
@.planning/phases/03-features/03-02-SUMMARY.md
</context>

<tasks>
<task type="auto">
  <name>Task 1: Build Dashboard layout</name>
  <files>src/components/Dashboard.tsx</files>
  <action>Create responsive grid with UserList and ProductList components. Use Tailwind for styling.</action>
  <verify>npm run build succeeds</verify>
  <done>Dashboard renders without errors</done>
</task>

<task type="auto">
  <name>Start dev server</name>
  <action>Run `npm run dev` in background, wait for ready</action>
  <verify>fetch http://localhost:3000 returns 200</verify>
</task>

<task type="checkpoint:human-verify" gate="blocking">
  <what-built>Dashboard - server at http://localhost:3000</what-built>
  <how-to-verify>Visit localhost:3000/dashboard. Check: desktop grid, mobile stack, no scroll issues.</how-to-verify>
  <resume-signal>Type "approved" or describe issues</resume-signal>
</task>
</tasks>

<verification>
- [ ] npm run build succeeds
- [ ] Visual verification passed
</verification>

<success_criteria>
- All tasks completed
- User approved visual layout
</success_criteria>

<output>
After completion, create `.planning/phases/03-features/03-03-SUMMARY.md`
</output>
```

---

## Guidelines

- Always use XML structure for AI parsing
- Include `wave`, `depends_on`, `files_modified`, `autonomous` in every plan
- Prefer vertical slices over horizontal layers
- Only reference prior SUMMARYs when genuinely needed
- Group checkpoints with related auto tasks in same plan
- 2-3 tasks per plan, ~50% context max
