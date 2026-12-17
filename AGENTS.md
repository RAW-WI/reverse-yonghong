# vividime 仓库协作说明

本仓库维护永洪 BI 报表逆向知识和生成器。按任务打开对应入口，再读所需资料。

| 要做什么 | 从这里开始 |
| --- | --- |
| 根据原型、SQL 或 ADS DDL 生成可导入报表 | [vividime-report](.claude/skills/vividime-report/SKILL.md) |
| 根据已有页面、资源导出或本机资产学习实现 | [vividime-learn](.claude/skills/vividime-learn/SKILL.md) |
| 按功能查配置、样例和证据 | [知识库索引](kb/README.md) |
| 决定文件放哪里、哪些入 Git | [仓库目录与归档规则](docs/仓库目录与归档规则.md) |
| 维护生成器、配置环境或找历史资料 | [文档索引](docs/README.md) |

## 页面开发约定

1. 新页面默认用 11.0 `workspace11` 和 `build11`，放在 `报告页面/<业务页面>/YONGHONG-BI/`。10.2 模板用 `workspace` 和 `yonghong/`。已有页面沿用实际工作区。页面内的 SQL、交付 jar、截图分别存入 `data/`、`out/`、`img/`。
2. 改 spec 后运行页面 `build.sh` 并把变更原因与验证结果追加到 `NOTES.md`。交付包与最终 spec 同源。本地自测时导入本次构建产物。
3. SQL 显式列和中文别名。改 SQL 时同步改对应查询名 `data.name` 或 `data.queries[].name`。过滤器 `col` 用查询输出列名；SQL 字符串参数 `?{NAME}` 的 `dtype` 用 `2`；本地 MySQL 客户端指定 `--default-character-set=utf8mb4`。
4. 新页面显式指定业务 `resource_folder`，且必须带执行环境层：`外部导入/本地/<板块>/<指标>_<yyyymmdd>`（10.2 本地 vividimeDesktop）或 `外部导入/工厂/<板块>/<指标>_<yyyymmdd>`（11.0 长安工厂平台）；`build`→本地、`build11`→工厂，`rebuild` 自动判，spec 可写 `"env":"本地"|"工厂"`。本机地址、连接和账户等按环境配置。参照[开发流程](docs/workflows/report-development.md)选择组件过滤、布局和构建方式。
5. 工厂平台由用户人工导入、绑定数据源和验收。脚本导入只用于本地 BI，线上由用户授权的核对限于只读。结构检查、本地同版本运行、数值对账、工厂验收分别留证。
6. 主题统一由仓库根 `theme.json` 决定（`local` 10.2 / `factory` 11.0）；新 spec 不要写 `theme`。换主题只改 `theme.json`（资产在 `themes/`），`python3 -m vdbi.cli theme` 查看生效配置。
