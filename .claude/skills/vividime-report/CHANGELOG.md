# 变更记录

## 2026-12-17 项目主题配置文件（仓库根 theme.json）

- 新增 `vdbi_tool/vdbi/theming.py`：读取仓库根 `theme.json`（`local` = 10.2 / `factory` = 11.0；可简写字符串；`themeFile` 相对配置；`VDBI_THEME_CONFIG` 覆盖；cwd 向上查找）。
- `build.py` 的 `themeId` 缺省改为项目主题（并 `apply_local_theme`：themeId + uniqueTheme 的 .thm 同键覆盖 + ref）；显式 `spec.theme` 仍优先。
- `build11.py` 的 theme 改由 theme.json 决定：`themePath`/`themeFile`（主题资产，没有则用 donor）。
- 资产：`themes/Classic Blue.thm`、`themes/新动力可视化项目.theme`；新增 `theme.json`；8 个 examples 与 workspace 模板去掉 `"theme"`；CLI 新增 `theme [--json]`；`tests/test_theming.py` 8 条；文档 `kb/guides/spec.md`「主题配置」、pitfalls 35、README、AGENTS 第 6 条。

## 2026-12-17 环境目录固定规则（本地 / 工厂）

- 环境层固化到资源目录：`外部导入/<本地|工厂>/<板块>/<指标名称>_<yyyymmdd>`。`build` → 本地（10.2 本地 vividimeDesktop），`build11` → 工厂（11.0 长安工厂平台），`rebuild` 自动判；spec 可写 `"env":"本地"|"工厂"`（别名 local/factory/10/11），与 profile 冲突会抛 `ValueError`。
- `naming.py` 新增 `ENV_LOCAL`/`ENV_FACTORY`、`normalize_env`、`env_for_profile`、`environment`、`env_prefix`；`resolve(..., profile=...)` 校验并补齐环境段；`build11.py`/`workspace.py` 传 `profile="11"`。
- 10.2 `page_id_for(name, env="本地")` 产出 `本地_<name>_<ts>_32`（`repack.py` 同步），本地页面 id 也以 `本地_` 开头；旧写法 `外部导入/<板块>/...` 自动补环境层，写错环境或不在 `外部导入/` 下直接报错。
- `tests/test_naming.py` 更新断言并新增 `EnvironmentRuleTest` 6 条；`tests/test_build11.py` 的 fixture `resource_folder: "AI生成"` 改为 `外部导入/工厂/测试/11页测试_20261217`。

## 2026-12-17 日期控件 / 一步重建 / 默认资源目录

- **日期控件不再变文本框**：`build.py` 新增 `_resolve_textparam_dtype`：`col` 绑 date 列时 `textparam` 默认 `elem_dtype:13`（timestamp→12、time→14）；新增 `kind:"dateparam"` 别名（自动 `elem_dtype:13`）；`elem_dtype:13` 与 `finput:0` 互斥会直接报错。
- **一步重建**：`python3 -m vdbi.cli rebuild <spec.json>`（自动判断 10.2/11.0，build → verify，打印 `timings_s`）。
- **默认资源目录**：`resource_folder` 缺省 → `外部导入/<板块>/<指标名称>_<yyyymmdd>`（`board`/`indicator` 字段，缺省 `未分类`/页面名），冲突自动 `_2`/`_3`（ledger `vdbi_tool/.generated_paths.json`）；`workspace`/`workspace11` 新增 `--board --indicator`。上文「`build11` 默认 `resource_folder=AI生成`」已由本条取代，仍不得在产品文案中出现 AI 字样。

## 2026-11-25 规则补充与技能归属

- **技能归属更正**：永洪页面规则写入 `.claude/skills/vividime-report`（规则 14 + `references/handoff.md` 自查项 9）；`yonghong-jar-page` 技能标记为**已弃用**，仅作历史参考。
- 新增硬性规则：页面名、标题/副标题、提示、注释、`resource_folder`、数据集目录、README/NOTES/交付说明中不得出现 `AI生成`、`AI 助手`、`Claude`、`大模型`、`智能生成` 等 AI 相关字样；`build11` 默认 `resource_folder=AI生成`，spec 必须显式覆盖为业务目录。
- 新增规则 15：新页面默认画布宽度固定 1920（`size` 首项），高度按内容取 900~1080；`references/spec.md` 示例与 `scripts/scaffold_spec.py` 骨架同步为 `[1920, 1080]`，表格/图表宽 1888。
- 在 `jdy/.claude/skills/` 下为 `vividime-report`、`vividime-learn` 建立目录链接（Windows 无管理员权限，使用 Junction），指向本仓库 `.claude/skills/`。
- 缘由：用户要求产物中不能出现 AI 相关描述；永洪页面统一走 `vividime-report` 流程。
