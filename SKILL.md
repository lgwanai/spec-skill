---
name: spec-skill
description: "为新项目、存量项目和复杂迭代进行规范驱动开发：确认交付形态、规划任务、执行验收与管理 Git worktree。适用于需要按需求选择 Skill、MCP、Agent 或页面，并分阶段交付的工作；不用于单纯问答或未经授权的发布。"
---

# spec-skill：规范驱动开发

默认用中文沟通；用户使用其他语言时跟随用户。保留命令、路径、代码和错误原文。没有注册斜杠命令时，按用户的自然语言意图读取对应命令文档，不假定宿主支持自动注册或可用工具。

## 开始前先判断

- **新项目或交付形态变更**：先了解目标、调用者、现有入口、期望结果与约束，按 [交付选型](references/delivery-selection.md) 推荐最小可行形态。不默认做页面或 App。用户未确认交付形态、入口、边界和立项许可前，只做只读澄清。
- **已有项目**：读取 `.planning/PROJECT.md`、`STATE.md` 和本阶段相关资料。沿用已确认的交付形态；没有清晰工程上下文时先做存量分析。
- **新建或实质变更 Skill**：按 [Skill 交付契约](references/skill-delivery.md) 确认触发边界、输入输出、流程、依赖、权限和验收。澄清期间在对话中提出契约草案和待决事项，获明确批准后再写入契约记录。契约可以随执行计划一起确认。未经明确批准不生成目标文件。生成不等于安装、发布或授权外部写入。

## 命令导航

只加载本次需要的命令及其引用文件。使用下表中的 `/spec-*` 名称，以免与宿主或其他 Skill 的同名命令冲突。

| 命令 | 适用情况 |
| --- | --- |
| [`/spec-new`](commands/spec/new.md) | 澄清需求、确认交付、立项 |
| [`/spec-map-codebase`](commands/spec/map-codebase.md) | 梳理存量项目 |
| [`/spec-plan`](commands/spec/plan.md) | 讨论阶段、生成和评审计划 |
| [`/spec-execute`](commands/spec/execute.md) | 执行获批计划 |
| [`/spec-verify`](commands/spec/verify.md) | 测试、验收与缺口复测 |
| [`/spec-transition`](commands/spec/transition.md) / [`/spec-next`](commands/spec/next.md) | 转阶段或判断下一步 |
| [`/spec-quick`](commands/spec/quick.md) | 在现有范围内完成小任务 |
| [`/spec-worktree`](commands/spec/worktree.md) | 按计划隔离开发、检查合并和发布 |
| [`/spec-health`](commands/spec/health.md) / [`/spec-config`](commands/spec/config.md) / [`/spec-help`](commands/spec/help.md) | 检查、配置、帮助 |

## Core Workflow

1. **澄清后立项。** 在 `PROJECT.md` 记录确认的交付和验收入口。若人参与操作、审批，或业务角色和权限影响行为，先定义 `DOMAIN.md` 和 `USE_CASES.md`，再映射到需求、路线图、计划和验收。未确认的角色权限不开放；纯机器调用不虚构用户界面。
2. **先确认阶段范围，再评审计划。** 从已确认的入口到可观察结果拆分。计划包含依赖、写入范围、`must_haves`、任务验收和适用的 `domain_trace`。按需运行计划和追踪校验。PRD 或缺口文件能替代一般讨论，不能替代未确认的交付决策和执行批准。
3. **按批准范围执行。** 用 [执行工作流](workflows/execute-plan.md) 逐任务实现、验证和提交。只有边界、依赖和写入范围独立的计划才并行；需要 worktree 时读 [Worktree 工作流](workflows/worktree.md)。暂停时记录状态和[交接点](templates/continue-here.md)。
4. **从实际入口验收。** 运行适用测试并验证承诺的行为。有人操作时，以用例角色走完整旅程，不绕过真实入口；机器调用用实际客户端或触发器验收。混合交付两类都做。发现阻碍、歧义或错误时修复并复跑；缺宿主、授权或安全数据时标记阻塞，说明拿到什么才能继续，不把静态检查当成通过。见 [验证工作流](workflows/verify-work.md)。
5. **合并和发布。** Worktree 未通过完整验证不得合并；最终候选按提交的发布清单核对。部分发布须获用户对具体候选提交和排除项的批准。集成验证后仅打包已验收的提交，不自动发布。详见 [Worktree 工作流](workflows/worktree.md)。

**确认优先级**：交付/立项、完整阶段计划执行、Skill 封装契约、未经授权的外部或破坏性动作、部分发布批准不能靠配置或快捷参数跳过。普通小改动可按 `/spec-quick` 执行明确授权的范围；`yolo` 或 `auto_advance` 最多减少非阻塞提示。发现规则冲突时保留确认门，不猜测同意。

## Templates

[规划文档索引](templates/README.md)列出项目、阶段和交接产物。仅在需要时加载。宿主的加载方式、常见失败与恢复步骤见 [使用与排障](references/usage-faq.md)。

## Implementation Examples

- “客服已在现有助手中处理工单，想统一摘要口径” → 推荐 Skill；确认触发、工单输入和结果留在当前对话，再在宿主中复验缺资料时不编造。
- “两个助手要读同一份库存，无需新增交互界面” → 推荐共享只读 MCP 工具；从实际客户端连接、发现、调用，区分零库存、未知货号和工具错误。
