---
name: spec-help
description: "按任务查找 spec-skill 命令、常见入口和排障说明。只提供信息，不启动工作流。"
---

# /spec-help：命令与帮助

按用户当前任务推荐下表中的标准名称。只做导航，不初始化、执行或修改文件。

| 命令 | 什么时候用 |
| --- | --- |
| `/spec-new` | 先澄清并确认交付，再立项 |
| `/spec-map-codebase` | 分析存量代码和工程约定 |
| `/spec-plan <阶段>` | 讨论、研究并评审阶段计划 |
| `/spec-execute <阶段>` | 执行已批准的计划 |
| `/spec-verify <阶段>` | 技术验证、真实入口验收与复测 |
| `/spec-transition` / `/spec-next` | 更新阶段或决定下一步 |
| `/spec-quick <任务>` | 完成小而清晰的改动 |
| `/spec-worktree <子命令>` | 隔离、合并与检查发布 |
| `/spec-health` / `/spec-config` | 检查规划资料或查看及修改配置 |
| `/spec-help` | 查看本说明 |

宿主没有注册斜杠命令时，可以说“加载 spec-skill，按立项流程先选交付物”。遇到找不到命令、验收受阻或发布失败，请查看 [中文使用指南与排障](../../references/usage-faq.md)。规划文件见 [模板索引](../../templates/README.md)。
