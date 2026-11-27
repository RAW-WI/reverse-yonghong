# 变更记录

## 2026-11-25 规则补充与技能归属

- **技能归属更正**：永洪页面规则写入 `.claude/skills/vividime-report`（规则 14 + `references/handoff.md` 自查项 9）；`yonghong-jar-page` 技能标记为**已弃用**，仅作历史参考。
- 新增硬性规则：页面名、标题/副标题、提示、注释、`resource_folder`、数据集目录、README/NOTES/交付说明中不得出现 `AI生成`、`AI 助手`、`Claude`、`大模型`、`智能生成` 等 AI 相关字样；`build11` 默认 `resource_folder=AI生成`，spec 必须显式覆盖为业务目录。
- 新增规则 15：新页面默认画布宽度固定 1920（`size` 首项），高度按内容取 900~1080；`references/spec.md` 示例与 `scripts/scaffold_spec.py` 骨架同步为 `[1920, 1080]`，表格/图表宽 1888。
- 在 `jdy/.claude/skills/` 下为 `vividime-report`、`vividime-learn` 建立目录链接（Windows 无管理员权限，使用 Junction），指向本仓库 `.claude/skills/`。
- 缘由：用户要求产物中不能出现 AI 相关描述；永洪页面统一走 `vividime-report` 流程。
