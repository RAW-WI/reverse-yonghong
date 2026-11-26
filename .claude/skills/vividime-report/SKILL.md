---
name: vividime-report
description: Build importable vividime (永洪 BI) report pages (dashboard jars) from data and JSON specs, including tables, charts, filters, parameters and live MySQL queries. Use when the user asks to 画/生成 vividime 报表页面、做 jar、做筛选/参数/图表/交叉表、把数据接到页面上，or mentions vdbi_tool, 报表页面, 永洪, 筛选条, 参数化查询, 电压/型砂/产能 报表.
---

# vividime 报表生成（数据 → 页面 jar）

把「建表/取数 → 写 spec → 生成 jar → 导入 BI → 验证截图」串成一条可复现流水线。
生成器在本仓库 `vdbi_tool/`，**不要手写二进制**；页面 = JSON spec + `python3 -m vdbi.cli build`。

## 独立页面开发节点

以原型、业务口径、ADS 结构、页面规范和验收用例为输入，完成页面设计、数据绑定、jar 构建、可用环境下的验证和交付说明。输入可来自文件、工厂资源导出或上游 agent 的说明。先按 [agent-contract.md](references/agent-contract.md) 整理元素与数据映射。

- 先查已验证的同类页面和工厂资源导出；新页面默认使用 11.0 资源部署流程。
- 组件和字段映射问题先自主查样例、知识库和工具。遇到未知控件、筛选、跳转或依赖时，使用 [vividime-learn](../vividime-learn/SKILL.md) 拆解资源包并记录证据。可逆的排版决定自行完成并记入页面工作区。
- 业务口径、表粒度、字段定义或目标环境有多种合理答案时，集中向上游反馈具体问题、影响、证据和建议选项。可继续制作标明假设的草稿，涉及未知口径的验收项标记待确认。
- 交付时逐项对照原型与验收用例，区分结构检查、本地运行验证和工厂验证。工厂资源部署和数据源确认由用户手动完成。

## 简单查询默认用组件过滤

新页面先写能直接预览的取数 SQL。显式输出筛选维度及其中文别名，简单筛选省略 `data.params`、`?{NAME}` 和动态 SQL 标签。复制旧 spec 时也要清理已用组件过滤替代的参数声明和控件。

- **条件固定且只作用于某张图或表**，在该元素上写 `filters:[{"col":"生产线","op":"eq","value":"铸造一线"}]`。`value` 是固定值，导入后对应组件的「过滤」配置。没有筛选需求时省略 `filters`。
- **用户需要在页面上切换产线、车间、状态等维度**，用同查询的永洪下拉列表过滤。当前生成器的无参数写法是 `filter_bar:true` 配合 `barfilter`（`filter:"filterlist"`），按交互需要加 `barcommit`。检查筛选列在查询输出中，且筛选前后聚合口径符合需求。
- **业务要求改变查询内部逻辑**，例如根据用户输入决定聚合前的明细范围、动态分组，或组件过滤无法表达指定口径，再评估 SQL 参数。记录原因、默认值或空值时仍可执行的 SQL，并验证首次预览。

可复制的 11.0 spec 和迁移步骤见[无 SQL 参数的过滤配方](references/recipes.md#0-110-无-sql-参数的过滤)。

使用原生下钻、Top N 或仪表前，查[钻取、排名与指标显示](../../../kb/13-钻取排名与指标显示.md)的配置与验收。仅控制排名数量的输入可由组件使用，固定 Top N 可在组件里直接设置数量。

需要切换图表度量、跨粒度汇总、绘制目标线或定时刷新时，查[动态列、多粒度表达式、目标线与刷新](../../../kb/16-动态列多粒度与刷新.md)的原生配置及验收样例。

## 从需求对接开始

拿到原型、指标口径和出湖 DDL 草案时就建页面工作区。在 README 的元素清单中记录每张图表的行粒度、筛选范围、分子分母、ADS 物理列、查询输出别名和一个可对账的例子。同页不同粒度可用 `data.queries` 分别对接，元素的 `query` 是从 0 开始的索引。

在提交 DWS 或出湖前，从 `vdbi_tool/` 运行以下命令。依赖仅供离线 SQL 分析使用，可装在项目虚拟环境中。

```bash
python3 -m pip install -r requirements-preflight.txt
python3 -m vdbi.cli preflight ../examples/电压趋势5min.json --ddl ../examples/电压趋势5min-建表.sql
```

10.2 和 11.0 工作区均可用 `bash build.sh --ddl data/ads.sql --database vividime` 一步预检再构建，先核对预检命令适用于当前 SQL 和 spec。预检读取 MySQL DDL 和 spec，核对源表、列、SQL 输出和组件绑定，不执行脚本。对照 `warnings` 核实类型转换。字段齐全后仍需用样例行验证聚合、筛选和业务数值。完整的原型评审方法、能力边界与验收证据见[开发适用性评估](../../../docs/开发适用性评估.md)。

## 两套环境：本地构建，工厂平台人工导入

### 目标平台：长安工厂内网（默认交付目标）

- 平台只给一个网页地址：`https://yonghong11.changan.com.cn`（用户浏览器登录后进入 BI 前端）。
  **没有**本机 Jetty、不暴露 bihome 目录、不暴露 MySQL。
- 内网**不允许随意新增模板/资源**。因此：
  - **不要**对目标平台执行 `vdbi.cli import`（会真的建资源）；
  - **不要**用无头浏览器在平台上点「提交 / 导入 / 新建 / 删除」；
  - 生成的 jar 与校验结果交给用户，由用户**手动**「资源树 → 导入」并绑定数据源。
- 需要看线上效果时：经用户同意后，用无头浏览器登录该地址做**只读**核对（截图 + 读 DOM + 看 SQL 日志），不写任何数据。

### 本地开发环境（可选，仓库维护者自测用）

| 项 | 值 |
|---|---|
| BI 服务 | `http://127.0.0.1:8090/bi/`（桌面端 vividimeDesktop 托管的 Jetty；**工厂环境不存在**） |
| bihome | `/Applications/vividimeBI/vividime/bihome`（仅本机） |
| 本地 MySQL | `docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime` |
| 本地页面 URL | `http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db` |

**环境相关的值一律外置，不要写死**：`--server/--user/--password`、`--bihome`、MySQL 命令。
spec 里的 `data.connection` / `data.connectionId`（如 `___CONNECTION___/vividime/dataphin湖仓结果数据`、`3113cc87-…`）是**本机示例值**；交付工厂时必须换成平台侧真实连接，或明确写「导入后请把查询绑定到贵方数据源」。

## Quick start

> **新页面默认走 11.0 资源部署**：`workspace11`，
> 然后 `build11` 生成原生 11.0 资源部署包（见工作流 E）。下面的 10.2 `build` 仅用于
> 旧页面/报告模板导入。

本地（有本地 BI 时，自测闭环）：

```bash
# 0) 建表 + 数据（中文一定要 utf8mb4）
docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime < examples/电压趋势5min-建表.sql

# 1) 写 spec（从 examples/README.md 挑同类页面抄，改 SQL/列/元素）
# 2) 生成 + 结构校验（必做）
cd vdbi_tool
python3 -m vdbi.cli build ../examples/电压趋势5min.json -o ../examples/out/电压趋势5min.jar
python3 -m vdbi.cli verify ../examples/out/电压趋势5min.jar      # 期望 "ok": true, "problems": []

# 3) 仅本地自测才导入；工厂平台跳过这步，交用户手动导入
python3 -m vdbi.cli import ../examples/out/电压趋势5min.jar --overwrite
```

工厂交付时无需启动 BI 服务。构建图表和明细表仍需本地 bihome 的组件模板，可通过 `build --bihome <目录>` 指定。组合图、页签和部分参数控件还会用到其中的示例页面。

```bash
cd vdbi_tool
python3 -m vdbi.cli build ../examples/xxx.json -o ../examples/out/xxx.jar
python3 -m vdbi.cli verify ../examples/out/xxx.jar
bash scripts/java_check.sh ../examples/out/xxx.jar    # 有匹配的产品类库和 JDK 时追加：真实类注册/解析校验
```

然后把「jar + spec + 建表/取数 SQL + 截图 + [references/handoff.md](references/handoff.md) 交付清单」交给用户，由用户导入并绑定数据源。

## 产物目录规范

11.0 资源部署页面用 `<页面目录>/YONGHONG-BI/`，10.2 模板页面用 `<页面目录>/yonghong/`。已有工作区沿用其实际路径。

```
<页面目录>/YONGHONG-BI/
  README.md   上下文卡：目标 / 上游原型 / 数据表 / 元素清单 / 当前状态 / 怎么改 / 怎么验证
  NOTES.md    决策与变更日志（追加：为什么这么选、踩了什么坑、待办）
  spec.json   生成器输入（唯一真源）
  build.sh    build + verify (+java_check)
  data/ out/ img/    SQL、jar、截图
```

开工先建：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli workspace11 "<页面目录>" --title "…" --table "…" --purpose "…"
# 体检：PYTHONPATH=. python3 -m vdbi.cli workspace11 "<页面目录>" --status
```

规矩：
- **接手先读** `README.md` → `NOTES.md` → 再动 `spec.json`；
- 每次改完 spec 跑 `build.sh`，并把「改了什么/为什么」追加到 `NOTES.md`（这是给下一个人/agent 的唯一线索）；
- jar 只在 `out/`，截图只在 `img/`；交付就是这两个 + `README.md`；
- 通用坑仍写回 [references/pitfalls.md](references/pitfalls.md)，这里只记本页特有的。

详见 [references/workspace.md](references/workspace.md)。

## 页面工作流

### A. 10.2 明细表 + 筛选条（用户点筛选 → SQL 出现 WHERE）
1. spec 顶层加 `"filter_bar": true`。
2. 元素：`text` 标题 + `产线筛选`（`kind:"barfilter", filter:"filterlist", col:"查询输出列名"`）+ `barfilter/filterlist` 的日期过滤（`filter:"date"`）+ `table` + `barcommit` 提交按钮。
3. 生成器会自动写页面标量：`hasFilterArea=false / filterArea=1 / filterAreaSize=0 / commitType=-1`。

### B. 10.2 参数化查询（需要动态 SQL 时）
1. `data.params: [{"name":"STIME","dtype":2}, …]`，SQL 里写 `<STIME> and ts >= ?{STIME} </STIME>`（空值整块消失）。
2. 参数控件元素 `kind:"combo"|"list"|"textparam"`，元素名 **不能**与参数名同名；`param` 指向参数名。
3. 默认值：`default_first: true`（取候选第一个）或 `values: [...]`。

### B2. 11.0 筛选控件：共享数据集（推荐）

1. 筛选控件和被过滤的图/表绑定**同一个查询资产**：控件 `query`/`pqinfo.src` = 图/表 `qinfos.src`。
2. 控件 `col` 写该查询的**输出列名**；加 `"page_param": false`（不生成页面 ParamInfo）。
3. 图/表 `filters` 的 `param` 直接写控件元素名：
   - 单选 combo：`{"col":"工序号","op":"eq","param":"工序"}`
   - 多选 list：`{"col":"工序号","op":"in","param":"工序"}`（`op=9` 数组）
4. 多选用 `kind:"list"`（`multi:true`、`show_select_all:true`）；不要用 combo 冒充多选。
5. 查询 SQL 保持普通 `where`，不要写 `<NAME>…</NAME>`，也不要 `data.params`；候选值由产品从共享查询取 distinct。
6. 不要为筛选单独建字典查询。多数据集页面只能绑定主数据集，候选边界要在 NOTES 中写明。
7. **级联筛选**：控件也可以用 `filters` 过滤自己的候选集，例如机型按已选工序过滤、模具按工序+机型过滤；
   `filters[].param` 写上游控件元素名（多选 `op:"in"`）。生成器把条件写进控件 `model.filter`（不写 `filterMap0`）。
8. 详情页的三个 list 控件建议 `select_all:true`（打开即全选）；这是候选查询状态的默认值，不改变数据口径。

详见 [references/filter-controls.md](references/filter-controls.md)。只有需要把条件下推到 SQL 时，才用“查询参数 + `<NAME>…</NAME>`”方案（见 B）。

### C. 10.2 图表（折线/多系列/超限标红/柱/饼）
1. `kind:"chart", chart:"line"`，`x:["时间"]`，多个 `y:[{col,color}]`（**每条线必须给 color**）。
2. 多系列 = SQL 透视成多列度量（`series` 传分组列名会崩）。
3. 超限标红：每条线拆「正常段/超限段」两个度量，超限段统一红色（见 references/recipes.md §5）。
4. 同一张图里不要放 288 点的高密度 bar/point 标记（会铺满或看不见）。
5. **组合图（11.0）**：`chart:"bar"` + `series:[{col,type:"bar"|"line",axis:"primary"|"secondary",color,label}]`；柱默认分组，`axis:"secondary"` 上右轴。示例见 references/spec.md「组合图」。

### D. 资源导出单页 → 完整资源部署包（免手写 spec）
1. 输入是「管理系统 → 资源部署 → 资源导出」的单页 jar（不是「导出为模板」）。
2. `PYTHONPATH=. python3 -m vdbi.cli clone <资源导出.jar> -o <页面.jar> --format resource --name <新页面名>`。
3. `resource`（默认）产物是 11.0 资源部署包：dashboard + SQL 查询 + 连接 + 主题/样式；单页源按完整闭包保留依赖页和两个连接，只改选中页面的名字/id。
4. 整包 jar 有多个 `selected=true` 页面时用 `--page <路径片段>`；`--folder` 指定目标目录；`--without-connections` 可去掉连接。
5. 报告模板 live 版用 `--format template`（单页、不带连接，目标环境需已有连接）。
6. 只支持 11.x 资源导出；导入实测前不要承诺「一定可导入」。

### E. spec → 原生 11.0 资源部署包（新页面默认）
1. 工作区用 `workspace11`，产物在 `<页面目录>/YONGHONG-BI/`。
2. spec 使用 `data.mode="live"`、`data.sql` 和 `data.columns`。按实际来源选择 `新动力` 或 `永洪填报`。多表或多页签用 `data.queries=[…]` 和元素 `"query": <下标>`。取数与筛选按[默认规则](#简单查询默认用组件过滤)选择；筛选控件优先与被过滤图/表共享同一 query，见 B2。
3. 运行页面工作区 `build.sh`，输出到该工作区的 `out/<页面名>.jar`。
4. 产物是原生 11.0 dashboard/query/connection 的资源部署包；连接默认带 `新动力`+`永洪填报`。
5. donor 库 `vdbi/bihome11/` 由 `scripts/make_bihome11.py` 从工厂资源导出生成；换版本后重跑。
6. 支持文本/柱/折线/堆叠柱/饼、表格、筛选/参数/按钮、`filter_bar`；`tabs` 已支持。

## 开发规则（违反必翻车）

1. **一次 build 对应一次导入**：`build_jar` 每次生成新的 query uuid。本地自测时 build 后必须紧跟 import；交给工厂时 jar 必须与最终 spec 同源，**禁止用旧 jar 配新 spec**。
2. **改 SQL 必须换 `data.name`**：服务端不覆盖同名查询资产，否则仍跑旧 SQL（报 `Unknown column …` 或旧数据）。
3. **元素名与查询参数同名分模式**：10.2 页面 ParamInfo 模式不能同名（`InvalidDependenceException`）；11.0 控件名直接引用 `?{控件名}`（日期/共享数据集筛选）时，控件名就是占位符名，不建同名页面 ParamInfo。同页元素名唯一。
4. **SQL 必须带中文别名**，不要 `select *`（会被重建成 `SELECT 序号 AS LONG_COL_0` → `Unknown column`）。
5. **过滤器 `col` 写查询输出列名**（服务端把查询包成 `SUB_QRY`，写基表列会 `Unknown column`）。
6. **`?{NAME}` 参数 `dtype` 用 2（字符串）**；`dtype=12` 会被绑成 JDBC `?`，SQL 文本不变 → 命中结果缓存不重查。
7. **中文数据入库/查询必须 `--default-character-set=utf8mb4`**，否则 `1#母线` 匹配不上、透视列全 NULL。
8. **明细表默认分页（11.0）**：`build11` 的 `paged` 默认 `true` + `rows_per_page=100` + `pageScrollType=0` + `fitWidth=false`（工厂 84/95 表都是分页；用户优化样板也用分页条）；10.2 `build` 仍默认 `paged=false`。只有明确要求「一屏滚出全部行」时才 `paged=false`。服务端导入会丢弃零值字段（首屏可能空，点一次「查询」即出数）。
9. **`commitType=2` 才是「提交」**；`9` 是「清空过滤」。
10. **时间/日期类过滤在 10.2 有缺陷**：Calendar 过滤器提交后退化成 `DefGQuery` 空网格且不发 SQL；日期参数控件选值不回写。默认今天请写进 SQL（`date(ts)=curdate()`）。
11. **不要对工厂平台自动导入/自动点操作**：内网不允许随意新增模板。脚本只负责产出 jar，导入由用户手动完成。
12. **连接不要跨环境复用**：`data.connection`/`connectionId` 是环境相关的；交付时写清楚「导入后需绑定贵方数据源」，或让用户提供其连接信息再生成。
13. **工厂平台无头浏览器只做只读核对**：可截图/读 DOM/看日志，不得点提交、导入、新建、删除。
14. **产物不得出现 AI 相关字样**：页面名、标题/副标题、提示、注释、`resource_folder`、数据集目录、README/NOTES/交付说明中，一律不得出现 `AI生成`、`AI 生成`、`AI 助手`、`Claude`、`大模型`、`智能生成` 等描述。资源目录必须用业务目录（如 `铸造五/工艺参数/<业务>`、`铸造五/高压参数`）；`build11` 的 `resource_folder` 默认值是 `AI生成`，spec 里必须显式覆盖。已存在于 spec/文档/旧 jar 中的，一并改掉并重建 jar。
15. **页面默认画布宽度 1920**：新页面 spec 的 `size` 第一项固定为 `1920`，高度按内容取 900~1080（默认 `[1920, 1080]`）；元素按 1920 宽排布（左右各留 16px，表格/图表宽约 1888）。不要沿用 1400/1600 的旧默认。
16. **筛选控件优先共享数据集**：控件 `query`/`pqinfo.src` 与被过滤图/表相同，`col` 写输出列，控件 `page_param:false`，图/表 `filters[].param` 写控件元素名（多选 `op:"in"`）。不要为下拉单独建字典查询；只有需要 SQL 下推时才用 `<NAME>…</NAME>` 参数。详见 [references/filter-controls.md](references/filter-controls.md)。
17. **11.0 详情页默认用「紧凑标题版」**（用户 2026-11-26 标准）：不再放独立的页面标题/副标题/段标题；第一行 y=15 放日期+筛选控件（**所有筛选控件 240×36**），查询按钮 **100×36**，默认贴最后一个筛选控件右侧；右侧放不下时自动移到该控件下方。第二行起直接是带标题的明细表/图（表 `showTitle=true`，标题写 `缸体（FD01） · 超差明细`），表/图标题由组件自身承载。图标题用 `title`，`rttitle` 写 `x/y` 列名（如 `铸造编号/超差量`），不要保留 donor 的 `产线/合格百分比_总和`。示例坐标见 [references/recipes.md](references/recipes.md) §2.2。
18. **资源包只带实际使用的连接**：`build11` 现在只打包查询 `connection` 引用到的连接；全页只查 `新动力` 时不再附带 `永洪填报`。需要双连接时在 `data.queries[].connection` 显式使用。
19. **组件内文字居中 / 图例无标题 / 选项卡顶部左侧**：表 `fmts.dFormatArray[].alignAndWrap=5`（内容、表头、标题都居中）；图标题默认居中；图例不写标题字段；`tabs` 默认 `dir=0`、`tabStyle=0`、`left/top=0`（顶部左侧）。

## 验证（分两级，工厂环境只做第一级 + 只读核对）

**第一级：本地结构检查（不需要 BI 服务、不需要平台权限）**

```bash
cd vdbi_tool
python3 -m vdbi.cli verify <jar>              # 结构自检：ok=true, problems=[]
bash scripts/java_check.sh <jar>           # 有匹配版本产品类库和 JDK 时追加
```

- 再自查 spec 的硬约束（硬规则 1~10）：SQL 有中文别名、过滤器 col 是输出列、`dtype=2`、`build` 后没有改过 spec 却复用旧 jar。
- 11.0 包不能用 10.2 产品类库证明可解析；版本不符或执行失败时记为未验证。11.0 工作区脚本需显式设置 `VDBI_JAVA_CHECK_11=1` 并配置 `VDBI_ROOT`，才执行产品类库校验，校验失败会使构建脚本失败。`verify` 只覆盖结构与部分引用，不能代替导入、渲染、交互和数据对账。
- 没有匹配的本地 BI 时，可交付结构检查过的草稿，并在交付说明中列出运行时和工厂验证待办。

**第二级：本地 BI 或经用户同意的只读核对**

```bash
docker exec local-mysql84 sh -c "tail -n 200 /tmp/mysql-general.log" | grep -i "select" | tail -3
```

- 绑定数据源后先预览查询，简单场景应可直接出数。仅有固定组件过滤的页面首次打开时，核对图表数据是否满足固定条件。
- 有交互筛选时核对未选择、选值、清空或全选后的结果。页面有「查询」按钮时按设计提交，并结合行数、指标或 SQL 日志确认过滤范围。
- 截图存档到对应工作区的 `img/`。

## 参考（按需加载，不要一次全读）

- [references/spec.md](references/spec.md) —— spec 全字段与元素类型速查
- [references/filter-controls.md](references/filter-controls.md) —— **筛选控件与图/表共享数据集**（多选/单选、页面 filter、与 SQL 下推的区别、多数据集边界）
- [references/recipes.md](references/recipes.md) —— 常见的页面配方
- [references/pitfalls.md](references/pitfalls.md) —— 坑位清单：现象 → 根因 → 修法（含工厂交付、11.0 紧凑样板）
- [references/verification.md](references/verification.md) —— 验证与排错手册（日志、错误码、反编译）
- [references/agent-contract.md](references/agent-contract.md) —— 独立页面 agent 的输入、执行与交付契约
- [references/handoff.md](references/handoff.md) —— **交付给工厂的清单**（用户手动导入、绑定数据源、验收点、回滚）
- [references/workspace.md](references/workspace.md) —— **产物目录规范**（README 骨架、NOTES 用法、接手检查单）
- [scripts/scaffold_spec.py](scripts/scaffold_spec.py) —— 生成最小 spec 骨架
- [examples/README.md](../../../examples/README.md) —— 现有 10 份 spec 的分类索引（按「我要做…」挑样例）
- 工厂 95 页实测知识库：[kb/factory/00-index.md](../../../kb/factory/00-index.md) —— 元素骨架 / 图表 mtype / 筛选参数 / 版式 / 查询资产 / 9 类页面布局参考（结论均带 N/95）
- 用户优化样板：[kb/15-11.0紧凑详情页样板.md](../../../kb/15-11.0紧凑详情页样板.md) —— 详情表 + TOP 图的紧凑顶栏、组件标题、分页表、级联筛选、单连接
- 深度背景：仓库 `docs/报表开发手册.md`、`docs/筛选组件实现.md`、`docs/逆向报告.md`
