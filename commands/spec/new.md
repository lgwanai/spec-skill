---
name: spec-new
description: "先澄清目标并确认交付形态，再初始化项目、定义需求与路线图。不默认使用界面。"
argument-hint: "[项目名称]"
---

# /spec-new：项目立项

1. **只读澄清。** 如已有 `.planning/`，先了解现状，不覆盖或重建。按问题推进，确认目标、调用方、现有入口、期望结果和限制；需要时参考 [提问指南](../../references/questioning.md)。
2. **确认交付后才立项。** 按 [交付选型](../../references/delivery-selection.md) 列出可行形态，给出推荐、入口、理由和不做什么。让用户明确确认交付边界和立项；在此之前不创建文件。新 Skill 后续还要确认 [Skill 交付契约](../../references/skill-delivery.md)，才能生成目标文件。
3. **建模人和业务。** 按 [PROJECT 模板](../../templates/PROJECT.md) 记录确认来源和验收入口。人参与操作、评审或审批，或业务角色、权限影响行为时，先建立 `DOMAIN.md` 和 `USE_CASES.md`，从用例推导权限。纯机器调用以公开契约验收；不适用时记录原因。
4. **定义范围与路线图。** 区分当期、后续和范围外需求；交互需求要对应到角色、用例和领域概念。按可观察结果拆阶段，关联需求 ID 和验收场景。
5. **生成规划基线。** 将 `PROJECT.md`、适用的领域/用例文档、`REQUIREMENTS.md`、`ROADMAP.md`、`STATE.md` 和 `config.json` 写入 `.planning/`。使用初始化脚本时，在批准后传用户确认的 `--deliverable`、`--entry-point` 和 `--confirm-delivery`；补齐理由、范围外内容、确认来源和验收入口。不要预造 `PLAN` 或 `SUMMARY`。

完成后说明已确认范围、下一个阶段和仍待回答的问题。未经阶段讨论和计划批准，不进入实现。
