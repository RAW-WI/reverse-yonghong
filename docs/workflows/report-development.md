# 永洪 BI 页面开发流程

接到原型、指标口径和 ADS DDL 草案后，按[页面 agent 契约](agent-contract.md)列出组件、数据粒度、筛选作用域、输出列和一组期望结果。从[功能索引](../../kb/README.md)和[样例库](../../examples/README.md)选择同版本实现。业务定义有多种合理答案时，在 README 或 NOTES 写清暂用假设及影响，集中请上游确认。

## 选择构建入口

| 任务 | 方法 |
| --- | --- |
| 新建工厂页面 | [初始化 11.0 工作区](workspace.md)，用 `build11` 生成「资源部署」包 |
| 修改 10.2 页面或生成报告模板 | `workspace` + `build`，需要同版 `bihome` 中的组件模板时传 `--bihome`。本地导入后的 Viewer 路径见[验证手册](verification.md) |
| 根据 11.x 资源导出复用原页 | `clone <源包> -o <页面工作区>/out/<新页面>.jar --format resource --name <新页面>`。多选中页时用 `--page`，需要控制部署位置时用 `--folder`。核对依赖页、查询、连接、主题、样式和可能复用的已有资产 |
| 根据资源导出生成报告模板 | `clone --format template`。模板 live 包默认省略连接，确认目标环境连接可用 |

一步完成：`python3 -m vdbi.cli rebuild <spec.json>`（自动识别 10.2/11.0，build → verify，打印耗时）。`resource_folder` 不填时默认 `外部导入/<本地|工厂>/<板块>/<指标名称>_<yyyymmdd>`，撞上已有路径会自动加后缀；日期控件用 `kind:"dateparam"` 或 `textparam` + `elem_dtype:13`（date 列会自动推断）。

**执行环境目录（固定规则）**：`外部导入/<环境>/<指标所属板块>/<指标名称>_<yyyymmdd>`，`<环境>` 只能是 `本地` 或 `工厂`。
本地 vividimeDesktop（10.2）用 `外部导入/本地/...`（页面 id 以 `本地_` 开头）；长安工厂平台（11.0）用 `外部导入/工厂/...`。
环境由构建 profile 推导：`build` → 本地、`build11` → 工厂（`rebuild` 自动判）；也可以在 spec 里显式写 `"env":"本地"`/`"env":"工厂"`（与 profile 冲突报错）。
显式 `resource_folder` 若没有环境层，会自动补上当前环境的目录；写成另一个环境或不在 `外部导入/` 下会直接报错——本地与工厂产物不得同目录混放。

新建 11.0 页面用 `data.mode:"live"`、`data.sql`（或 `data.table` + `schema`）、`data.columns` 和 `elements`。多查询使用 `data.queries`，元素 `query` 下标从 0 起。显式填写业务 `resource_folder`；数据集目录、页面及交付 README、NOTES 和用户可见文案使用业务名称。`build11` 只打包查询实际引用的连接，根据数据来源设置 `新动力` 或 `永洪填报`；`clone` 的 `resource` 模式按原资产依赖处理连接。donor 库和完整命令见 [CLI 手册](../../vdbi_tool/README.md)的「原生 11.0 资源部署包」。

## 筛选与查询

- SQL 显式输出列和中文别名，过滤器 `col` 指查询输出列。修改 SQL 时改对应的查询名，避免同名资产复用旧 SQL。
- 组件固定条件用 `filters` 的 `col`、`op`、`value`。同一查询内用户切换维度时，可以使用 `filter_bar` + `barfilter`，或按[共享数据集配方](../../kb/guides/filter-controls.md)复用该查询驱动 `combo` / `list` 筛选控件。核对未选择、选值、清空、全选、级联刷新及是否影响其他查询。
- 简单筛选保持 SQL 可独立预览，迁移时移除已替换的参数声明和控件。业务要求在聚合前改变范围、动态分组等查询内部逻辑时才用 SQL 参数，记录默认值和空值行为。查询字符串参数 `?{NAME}` 用 `dtype:2`。10.2 页面 ParamInfo 模式的元素名和参数名需区分；11.0 直接用控件名传参时用 `page_param:false` 避免同名页面参数。
- 现有 ADS MySQL 建表脚本可用 `bash build.sh --ddl data/ads.sql --database vividime` 做离线预检后再构建。预检依赖见 `vdbi_tool/requirements-preflight.txt`。检查表、列、类型告警和绑定后，使用具体数据复核聚合与数值。本地 MySQL 客户端指定 `--default-character-set=utf8mb4`。

## 11.0 布局和组件默认值

- 新页面画布默认 `[1920, 1080]`，高度按内容调整。详情页按 [11.0 紧凑样板](../../kb/15-11.0紧凑详情页样板.md)安排，第一行 `y=15` 放日期及筛选控件（240×36），查询按钮（100×36）贴最后一个控件右侧，空间不足时放到其下方。表和图用组件标题，图轴标题对应实际列名。
- 明细表默认分页，`rows_per_page=100`、`pageScrollType=0`、`fitWidth=false`；10.2 默认不分页。表内容、表头和标题居中，图标题居中，图例省略标题，页签默认顶部左侧。
- 用[配方](../../kb/guides/recipes.md)核对组合图、折线、超限分色和默认日期。多系列折线用明确的度量和颜色，组合图按系列指定类型和轴。已知版本边界与修法见[踩坑清单](../../kb/guides/pitfalls.md)。

## 构建与验收

改完 spec 运行本页 `build.sh`，确认 `verify` 并在 `NOTES.md` 追加变更。可用对应版本 JDK 和产品类库追加解析校验。11.0 工作区脚本用 `VDBI_ROOT` 和 `VDBI_JAVA_CHECK_11=1` 启用对应解析校验。10.2 本地 BI 只验证其支持的模板。

按[验证手册](verification.md)和[交付清单](handoff.md)记录结构、同版本运行与交互、ADS 数值对账和工厂人工验收。首次打开和查询提交要分别核对。截图归单页 `img/`，把未验证的条件或动作写到交付说明。工厂导入和数据源绑定由用户人工完成。

## 项目主题

默认主题统一读仓库根 `theme.json`（`local` 10.2 / `factory` 11.0，资产在 `themes/`）；spec 不写 `theme` 即继承。`python3 -m vdbi.cli theme` 查看；细节见 `kb/guides/spec.md`「主题配置（theme.json）」。
