---
name: spec-config
description: "Show or update .planning/config.json settings. Displays current configuration and allows changing mode, granularity, workflow toggles, and other settings."
---

# /spec-config — Configuration Management

Trigger the `spec-skill` skill and manage `.planning/config.json` settings.

## When Invoked Without Arguments

Display the current configuration with key settings highlighted:

```
# Current Configuration

Mode: interactive
Granularity: standard
Research: enabled
Plan check: enabled
Verifier: enabled
Parallel execution: enabled (max 3 agents)
Worktrees: disabled
Gates: all enabled (8 checkpoints)

Full config: .planning/config.json
```

## When Invoked With Arguments

```
/spec-config mode yolo              # 减少非阻塞提示，不跳过硬门禁
/spec-config granularity fine       # More granular phases (8-12)
/spec-config parallel off           # Disable parallel execution
/spec-config worktrees on           # Enable git worktrees for independent plans
/spec-config research off           # Skip research before planning
/spec-config discuss assumptions    # Use codebase-first discovery
/spec-config show                   # Show full config.json
```

## Common Settings

| Setting | Values | Effect |
|---------|--------|--------|
| `mode` | `interactive`, `yolo` | 交互确认或减少非阻塞提示 |
| `granularity` | `coarse`, `standard`, `fine` | Phase count (3-5 / 5-8 / 8-12) |
| `workflow.research` | boolean | Research before planning |
| `workflow.plan_check` | boolean | Verify plans before execution |
| `workflow.verifier` | boolean | Verify must_haves after execution |
| `workflow.discuss_mode` | `discuss`, `assumptions` | Interview vs codebase-first |
| `parallelization.enabled` | boolean | Run independent plans in parallel |
| `worktrees.enabled` | boolean | Use git worktrees for independent plan branches |
| `worktrees.base_dir` | string | Parent directory for generated worktree paths |
| `worktrees.branch_prefix` | string | Branch prefix for generated worktree branches |

See `templates/config.json` for the full schema.

配置只能减少非阻塞提示。交付立项、完整阶段计划执行、Skill 生成契约、未授权的外部或破坏性操作及部分发布批准，以 [SKILL.md](../../SKILL.md) 的确认优先级为准；`gates` 或 `auto_advance` 不能绕过这些条件。
