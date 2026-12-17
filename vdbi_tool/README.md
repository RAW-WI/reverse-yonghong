# vdbi_tool —— 永洪 BI 报表页面生成器

把「拖拽配置出来的报表页面」变成「一份 JSON / 一段 SQL 生成的 jar」。

- 输入：页面名、画布尺寸、数据（手写行，或一段能查到本地 MySQL 的 SQL）、元素列表（文本/图表/表格）
- 输出：可直接在永洪 BI 里导入的 `.jar`
- 不依赖任何第三方库（只用 Python 标准库），也不依赖运行中的 BI 服务端

配套文档：

- [`docs/报表开发手册.md`](../docs/报表开发手册.md)：**照着做就能出页面**（spec 速查 / 参数 vs 过滤 / 12 条坑 / 验证流程）
- [`docs/筛选组件实现.md`](../docs/筛选组件实现.md)：筛选控件反编译级源码分析（351→401→319→SQL）
- [`docs/逆向报告.md`](../docs/逆向报告.md)：二进制格式、机制、跨版本、验证方式
- [`kb/09-套路库.md`](../kb/09-套路库.md)：句式与模板（§11 参数化、§12 数据筛选）

---

## 快速开始

```bash
cd vdbi_tool

# 1) 看一眼示例规格
python3 -m vdbi.cli example

# 2) 直接从本地 MySQL 生成一个看板
python3 -m vdbi.cli build ../examples/发动机节拍看板.json -o out/节拍看板.jar

# 3) 结构自检
python3 -m vdbi.cli verify out/节拍看板.jar

# 4) 用产品自己的反序列化器再验一遍（需要已安装 /Applications/vividimeBI）
./scripts/java_check.sh out/节拍看板.jar

# 5) 看看任何 jar / .db / .sqry / .conn 里面是什么
python3 -m vdbi.cli inspect ../报告页面/发动机节拍详细数据.jar

# 6) 把真实 jar 解包→重序列化→重新打包，条目逐字节不变（格式自证）
python3 -m vdbi.cli rewrite ../报告页面/发动机节拍详细数据.jar /tmp/rewritten.jar

# 7) 直接推进运行中的服务端（走产品自己的导入 RPC）
python3 -m vdbi.cli import out/节拍看板.jar --overwrite

# 8) 把「资源导出」单页 jar 克隆成完整资源部署包（11.0，含 SQL/连接/依赖页）
python3 -m vdbi.cli clone ../报告页面/工厂已有页面导出/资源导出/工艺节拍.jar \
    -o out/工艺节拍-部署.jar --format resource --name 工艺节拍-部署

# 9) 从 spec 生成原生 11.0 资源部署包（输出到 <页面目录>/YONGHONG-BI/out/）
python3 -m vdbi.cli build11 "../jdy/铸造五/.../缸盖机加上线/YONGHONG-BI/spec.json"
```

运行环境：Python 3.11+（实测 3.14），macOS。要连本地 MySQL 需要 `docker` 与容器 `local-mysql84`
（见 [macOS 本地环境](../docs/Mac本地环境.md)）。Windows 见[本机环境说明](../docs/Windows逆向环境.md)。

## 项目默认主题 theme.json（仓库根目录）

生成器的默认主题统一读**项目根目录的 `theme.json`**（不再每个 spec 写 theme）：

```jsonc
{
  "name": "新动力可视化项目",
  "local":   { "themeId": "SYSTEM_CLASSIC_BLUE", "themePath": "system/Classic Blue",
               "themeFile": "themes/Classic Blue.thm" },
  "factory": { "themeId": "custom_4D9370CF-650C-4D7E-95AB-7D08AD6E530B",
               "themePath": "custom/新动力可视化项目",
               "themeFile": "themes/新动力可视化项目.theme" }
}
```

- `local` → 10.2 `build`（`theming.apply_local_theme`：themeId + uniqueTheme 的 .thm 同键覆盖 + ref）；
  `factory` → 11.0 `build11`（theme 资产取自 `themeFile`，没有则用 donor 里的主题）。
- 每节可简写为字符串；`themeFile` 相对 theme.json，10.2 `.thm` zlib 条目，11.0 theme 资产原始字节；主题资产在 `themes/`。
- 查找：`VDBI_THEME_CONFIG` → 从 cwd 向上找 `theme.json` → 仓库根。显式 `spec.theme` 仍可覆盖（优先级最高）。
- `python3 -m vdbi.cli theme [--json]` 查看当前生效主题；改主题只改 theme.json，项目所有页面默认一致。
- 例子/workspace 模板中的 `"theme"` 已去掉（继承项目主题）。
- 10.2 提醒：只改 themeId/uniqueTheme 肉眼可能看不到变化（元素模板自带显式 fmt）。

---

## 规格（spec）格式

```jsonc
{
  "name": "发动机节拍看板",          // 页面名（也是 jar 里的目录名）
  "size": [1180, 760],               // 画布像素尺寸
  "user": "admin",                   // creator/modifier
  // theme 可省：默认取仓库根 theme.json（见「项目默认主题 theme.json」）
  "id": "可选，自定义页面 id",        // 默认 <名>_<毫秒>_32

  "data": {                          // 二选一：sql 或 columns+rows
    "name": "发动机节拍明细",         // 内嵌快照名（元素 src 指向它）
    "sql": "select production_line, cycle_time_s from engine_machining_takt",
    "container": "local-mysql84",    // 可选，默认就是它
    "database": "vividime",
    "user": "root", "password": "123456",
    "limit": 5000                    // 可选，截断行数
  },

  "elements": [ /* 见下 */ ]
}
```

`data` 也可以不给 `sql`，直接给数据：

```jsonc
"data": {
  "name": "销售",
  "columns": [
    {"name": "产品种类", "label": "产品种类", "type": "string", "dim": true},
    {"name": "总成本",   "label": "总成本",   "type": "number", "dim": false}
  ],
  "rows": [["咖啡", 1234.5], ["茶", 987.6]]
}
```


### 出湖前的字段检查

在 `vdbi_tool/` 内安装可选依赖后，可以用最终的 MySQL DDL 校验源列、查询输出与图表绑定。已存在的表无需导出数据。命令不连接数据库；类型推断差异会列在 warnings 中。具体检查范围与业务验收案例见[开发适用性评估](../docs/开发适用性评估.md)。

```bash
python3 -m pip install -r requirements-preflight.txt
python3 -m vdbi.cli preflight ../examples/p111_capacity_match.json --ddl ../examples/sql/p111_capacity.sql --database vividime
```

### 实时取数（live 模式）

默认模式（快照）会把查询结果嵌进 jar，导入后页面自带数据、最多 5000 行。
工厂场景需要「打开页面时查库」，把 `data.mode` 设为 `"live"`：

```jsonc
"data": {
  "mode": "live",
  "name": "铝水偏差实时查询",                 // 查询资产名
  "folder": "质量数据",                       // 查询资产所在目录
  "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
  "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
  "sql": "select workshop_name as 车间 from vividime.ads_qos_molten_aluminum_deviation_analysis_d_full",
  "columns": [{"name": "车间", "type": "string"}]   // SQL 的输出列
}
```

live 模式下：

- 不执行 `sql`、不嵌数据，`columns` 只用来声明元素可绑定的列。
- jar 里多一个条目 `Query-16897-<folder>/<name>`，body 是「类索引 + writeData(hints=130)」，
  与产品自己导出的 jar 完全一致（磁盘上的 `.sqry` 是裸 zlib 载荷，jar 里必须带类索引）。
- 页面元素 `src` 写成 `AssetRef{16897, "<folder>/<name>", assetId}`；导入时服务端会给查询
  重新分配 assetId，并**同步改写页面里的引用**（已验证）。
- 页面不再有 `.eqry` 快照条目，数据来自数据库；`connection` 必须事先在服务端建好。

已验证的一步到位流程：`build` → `verify` → `java_check` → `import`，导入后
`bihome/query/<folder>/<name>.sqry` 与 `bihome/dashboard/__template__/<page>/<page>.db`
同时落盘，服务端 lineage 记录 `Query` 与 `Dashboard` 的依赖关系。

### 从「资源导出」克隆完整页面（资源部署包 / 报告模板）

工厂的「资源部署 → 资源导出」单页 jar 与「导出为模板」不同：它带 dashboard、
查询资产（16897/16904/16910/16916）、SQL、连接、主题和表格样式，dashboard 里是
**live 查询引用**。`clone` 有两种输出：

**默认：资源部署包（11.0，推荐）**

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli clone \
  "../报告页面/工厂已有页面导出/资源导出/工艺节拍.jar" \
  -o ../报告页面/工厂已有页面导出/资源导出/工艺节拍/yonghong/out/工艺节拍-部署.jar \
  --format resource --name 工艺节拍-部署
```

产物结构（资源部署入口）：

```text
metaInfo                         # ptype=z, over=false
Dashboard-16640-R2-按项目/.../<pageName>
Query-16897-D2-按项目/...         # 原 SQL / 直连表
Query-16904/16910/16916-...       # 组合 / 流程 / REST
Query-16903-___CONNECTION___/...  # 连接（默认随包）
Theme-17408-custom/...            # 共享主题
TableStyle-17920-custom/...       # 表格样式
```

单页源 jar 默认按**完整闭包**处理：保留全部 dashboard（含 `提交` 按钮链接的依赖页）、
查询、连接、主题/样式，只把 `selected=true` 的页面改名/改 id。这样 `提交4` 的
「机加产线信息统一表维护」跳转和 `永洪填报` 依赖页都在包内。

**可选：报告模板 live 版（单页、不带连接）**

```bash
PYTHONPATH=. python3 -m vdbi.cli clone <源.jar> -o out/<页面>.jar \
  --format template --name <页面>
```

产物是 `Dashboard-16640-__template__/<pageId>/<pageName>` + `Query-16897-...` 的报告模板
jar；目标环境需已有连接。适合走「报告模板」导入。

要点：

- **布局原样保留**：dashboard 只改页面 id、参数 owner；不重排元素。
- **默认新页面名 `<源名>-live`**：避免导入时覆盖源页面；要同名用 `--name <源名>`。
- **查询仍是 live**：导入后按原 SQL 查库；不再依赖 `.eqry` 快照。
- **连接**：`resource` 默认随包携带（完整部署包），`--without-connections` 可关闭；
  `template` 默认不带，`--with-connections` 可强制带。
- **目标目录**：`--folder <目录>` 相对 `R2-按项目/R2_P010 HE三期可视化开发项目/`；
  默认沿用源页面父目录。
- **单页选择**：整包 jar 有多个 `selected=true` 页面时，用 `--page <路径片段>` 指定。
- **校验**：`python3 -m vdbi.cli verify <out.jar>` 会自动识别 11.0/10.2；克隆产物应满足
  `ok=true`、`wire_profile=11.0`；资源包还会列出 `pages` 与全部 `live_queries`。
- 本命令只支持 **11.x** 资源导出（工厂 11.0.6b）。

### 原生 11.0 资源部署包（`build11`，新页面默认走这条）

`build11` 用资源导出里的 **11.0 元素 donor**（`vdbi/bihome11/`）组装页面，输出
**原生 11.0** 的 dashboard / query / connection，并打包成「资源部署」整包：

```bash
cd vdbi_tool
# 建工作区（后续新页面默认用 YONGHONG-BI/ + build11）
PYTHONPATH=. python3 -m vdbi.cli workspace11 "<页面目录>" \
  --title "…" --table "…" --purpose "…"
# 生成（默认输出 <页面目录>/YONGHONG-BI/out/<页面名>.jar）
PYTHONPATH=. python3 -m vdbi.cli build11 "<页面目录>/YONGHONG-BI/spec.json"
```

产物：

```text
metaInfo                         # ptype=z, over=false
Dashboard-16640-R2-按项目/.../<page>
Query-16897-D2-按项目/.../<query>  # live SQL / 直连表
Query-16903-___CONNECTION___/...  # 只带查询实际使用的连接
Theme-17408-custom/新动力可视化项目
TableStyle-17920-custom/...       # 8 个
```

要点：

- **页面体是原生 11.0**：dashboard `ver=11.0`、class `g5.db.Dashboard`；查询资产 `#46`；
  主题/样式/连接来自 11.0 资源导出。
- **spec 沿用现有格式**：`data.mode="live"`，`data.sql`（或 `data.table` + `data.schema`）、
  `data.columns`、`data.params`、`elements`；`data.connection` 写 `新动力` / `永洪填报`。
- **资源目录**：`resource_folder` 或 `--folder`，拼在
  `R2-按项目/R2_P010 HE三期可视化开发项目/` 下。**不填时默认 `外部导入/<本地|工厂>/<板块>/<指标名称>_<yyyymmdd>`**
  （板块取 spec 的 `board`，指标取 `indicator`，缺省 `未分类`/页面名）；生成前查已有 jar/manifest 路径 +
  `vdbi_tool/.generated_paths.json` ledger，撞名自动加 `_2`/`_3`（同一 spec 重生成同路径允许）。
- **执行环境目录（固定规则）**：`<环境>` 只能是 `本地`（10.2 本地 vividimeDesktop / 本地服务，页面 id 也以 `本地_` 开头）
  或 `工厂`（11.0 长安工厂平台）。`build`→本地、`build11`→工厂，`rebuild` 自动判；spec 可显式写 `"env":"本地"|"工厂"`（与 profile 冲突报错）。
  显式 `resource_folder` 缺少环境层会自动补；写成另一个环境或不在 `外部导入/` 下会抛 `ValueError`。
- **日期控件**：用 `kind:"dateparam"`（= `textparam` + `elem_dtype:13`）或 `textparam` 且 `col` 绑定 date 列
  （生成器会自动推断 `elem_dtype:13`）；`finput:0` 是纯文本框，与日期选择器互斥，同时写会报错。
- **一步重建**：`python3 -m vdbi.cli rebuild <spec.json>`（自动识别 10.2/11.0，build → verify 并打印耗时）。
- **查询目录**：`data.folder`（默认页面名），拼在
  `D2-按项目/D2-P010 HE三期可视化开发项目/` 下。
- **多查询/多表**：`data.queries=[{name,folder,sql/table,columns,params,connection}, …]`，
  元素用 `"query": <下标>` 绑定不同查询；页签/多表页用这个。
- **标准控件尺寸**：筛选控件默认 240×36，查询/提交按钮默认 100×36；按钮不写 `pos` 时自动贴最后一个筛选控件右侧，放不下就移到其下方。
- **表格文字居中**：生成器把表格 `fmts.dFormatArray[].alignAndWrap` 统一写 5；图表有 `title` 时显示组件标题，图例默认不显示标题。
- **页签默认顶部左侧**：`tabs` 生成 `dir=0 / tabStyle=0 / left=0 / top=0`；可用 `tab_dir`/`tab_style` 覆盖。
- **简单过滤**：固定值用 `filters:[{col,op,value}]`（如 `{"col":"生产线","op":"eq","value":"铸造一线"}`，
  `col` 为查询输出列名，`in` 的 `value` 为非空数组）；组件确实依赖参数时用
  `filters:[{col,op,param,type?,dtype?,db_type?,dim?}]`（op=`eq|in|gt|ge|lt|le|like`）。两者都写入元素的
  `filter`/`filterMap0`（产品「过滤」编辑器同款）；不要在元素过滤里重复写 SQL `<...>` 块。用户切换维度用
  `filter_bar:true` + `barfilter`。
- **级联筛选**：`list`/`combo` 控件也可加 `filters:[{col,op,param}]`，只写入控件 `model.filter`（不写 `filterMap0`），
  `param` 是上游控件元素名；例如机型按工序过滤、模具按工序+机型过滤。
- **详表默认分页（11.0）**：`title` 会打开表头；`build11` 的 `paged` 默认 `true`、`rows_per_page` 默认 100、`col_width` 默认 100。
  需要单表滚动时显式 `"paged": false`（10.2 `build` 默认 `false`）。`rtqinfo.aggregate` 与 `qinfos[0].aggregate` 同步为 true。
- **图标题**：有 `title` 时打开 `cinfo.xtitle.visible`，并写 `rttitle=x/y 列名`；无 `title` 时隐藏。
  颜色同时写 `DefColorGuide.color` 与 `cpattern.color/rtcolor`，避免两套槽不一致。
- **连接只带实际使用的**：查询都用 `新动力` 时资源包只带一个连接，不再附带 `永洪填报`。
- **参数控件筛选**：控件与图/表共享同一 `query`，图/表 `filters[].param` 写控件元素名，控件加 `page_param:false`；
  不建字典查询。需要下推到 SQL 时才用 `<NAME> … </NAME>` 可选块。
- **元素支持**：文本、柱/折线/堆叠柱/饼、表格、`filterlist`/`date` 画布筛选、参数控件
  （`list` 多选 / `combo` 单选 / `textparam`；`textparam` + `elem_dtype:13` = 日期选择器，
  `finput:0` = 纯文本框）、查询按钮、`filter_bar` 筛选条；`tabs` 已支持。
- **连接按需随包**：只打包查询 `connection` 引用到的连接；全页都用 `新动力` 时只带一个连接，目标环境已有同名连接时导入会复用/更新。
- **11.0 donor 库**：`vdbi/bihome11/` 是从工厂资源导出自动生成的，换版本后跑
  `PYTHONPATH=. python3 scripts/make_bihome11.py` 重新生成。
- **donor 残留已清**：page_base 清空 `calcs`/`actionParameters`/`vAction`/`navigation`，
  chart/table 清空 donor 的 `filter`/`filterMap0`；否则打开页面时
  `RTDashboard.clearElemFullScreen` 会因找不到 donor 元素/查询而 NPE。
- **不是报告模板**：导入入口是「资源部署」，不是「报告模板」。

### 元素

公共字段：`kind`、`name`（元素名，页面内唯一）、`pos` `[x,y]`、`size` `[w,h]`。

| kind | 字段 | 说明 |
|---|---|---|
| `text` | `text` | 文本内容 |
| `chart` | `chart`、`x`、`y`、`title` | 图表 |
| `table` | `cols`、`title` | 明细表 |

`chart` 的 `chart` 取值 → 内部 `mtype`：

| 名称 | mtype | 名称 | mtype |
|---|---|---|---|
| `bar` | 1 | `line` | 2 |
| `stack_bar` | 513 | `stack_line` | 514 |
| `bar_3d` | 257 | `area` | 8 |
| `stack_bar_3d` | 769 | `stack_area` | 520 |
| `pie` | 528 | `pie_3d` | 784 |

`y` 是度量列表，每项 `{"col": "列名", "agg": "sum|count|avg|dcount|max|min|none", "label": "显示名"}`；
多个 y 项就是多系列（可做组合图）。`x` 是维度列名列表。

`table` 的 `cols` 是列名列表（顺序即显示顺序），列类型自动从数据推断。

`textparam` 的控件类型：`elem_dtype:13` = 日期选择器（`TextParamModel dtype=13` + `DateInput type=13` + `def1`）；`12`=时间戳、`14`=时间、`2`=字符串；`finput:0` = 纯文本框。日期控件元素名可直接写 `?{NAME}` 占位符并配 `page_param:false`；日期列在 `columns` 里写 `type:"date"`，SQL 用 `cast(... as date)`。详见 `kb/14-文本参数控件类型.md`。

---

## 作为 AI Agent 的工具接入

工具对外的契约就是「**一个 JSON spec → 一个 jar**」，非常适合让 Agent 直接产出：

```python
from vdbi import build, verify

spec = {...}                       # Agent 生成
build.build_jar(spec, "out/看板.jar")
assert verify.verify_jar("out/看板.jar")["ok"]
```

Agent 侧可以这样分工：

1. **理解需求** → 决定要几个图、什么类型、按哪列分组、用什么聚合；
2. **取数**：`data.sql` 直接给 SQL（工具内部 `docker exec mysql` 执行），或自己算好 `rows` 传进来；
3. **排版**：按 1180 宽 / 12 栅格算 `pos`/`size`；
4. **自检**：`verify` 必须 `ok: true`；有产品安装时再跑 `scripts/java_check.sh`。

命令行同样可以：

```bash
python3 -m vdbi.cli build spec.json -o out.jar && python3 -m vdbi.cli verify out.jar
```

---

## 代码结构

```
vdbi/g5io.py          二进制编解码（唯一与格式强相关的模块）
vdbi/index_data.json  类索引 → 类名（1367 条）
vdbi/build.py         规格 → 10.2 页面 AST → 模板 jar
vdbi/build11.py       规格 → 原生 11.0 资源部署包（donor 库 + build.py 元素逻辑）
vdbi/bihome11/        11.0 donor 库（由 scripts/make_bihome11.py 自动生成）
scripts/make_bihome11.py  从资源导出 jar 重建 11.0 donor 库
vdbi/repack.py        资源导出单页 → live 查询模板 jar / 资源部署包（clone）
vdbi/inspect.py       jar/.db/.sqry/.conn → 可读树
vdbi/verify.py        生成物结构自检
vdbi/cli.py           命令行
vdbi/png.py           占位缩略图（纯标准库）
vdbi/templates/page_base.bin   空白页面骨架（从真实导出页清空而来）
java/VdbiCheck.java   用 product.jar 校验生成物（最强校验）
tests/test_vdbi.py    端到端自测
```

`g5io.py` 的 API：

```python
parse(bytes, hints=2) / serialize(node)            # jar 条目（带 classIndex）
parse_data(bytes, hints=2) / write_data(entries)   # .db/.sqry/.conn 的明文载荷
decode_db(raw) / encode_db(entries)                # 上面 + zlib
S/B/BY/I/L/SH/DIM/PT/ARR/INFO/MAP_STD/ASSETREF     # AST 构造助手
map_dict / map_get / map_set                       # map 节点读写
```

---

## 验证

```bash
python3 -m unittest discover -s tests -v
```

覆盖：

1. 样本 jar 的页面 + metaInfo **逐字节往返**；
2. 真实 `.db`/`.conn` **重新编码逐字节一致**；
3. 生成 jar 的结构自检（元素类、引用、快照、往返）；
4. 各图表类型的 `mtype` 落点；
5. 内嵌快照的数据与输入一致；
6. 连 MySQL 生成 → 自检 → **产品反序列化器读入 `unread=0`**。

---


### 参数控件筛选：优先「共享数据集 + 页面 filter」

11.0 样例 `下拉列表参数_控件与下拉参数_控件的区别 (1).jar` 的写法：单选下拉、多选下拉和被过滤图表
**用同一个 Query-16897**，控件用 `pqinfo` 从该数据集取候选，图表用页面 `filter` 引用控件名：

```jsonc
"data": {
  "mode": "live",
  "sql": "select 工序号, 机型号, 模具号, 被测参数名称, … from t where …"   // 不再建字典查询
},
"elements": [
  {"kind": "list", "name": "工序", "query": 0, "col": "工序号", "label": "工序号",
   "multi": true, "show_select_all": true, "page_param": false,
   "pos": [16,60], "size": [240,34]},
  {"kind": "combo", "name": "参数", "query": 0, "col": "被测参数名称", "label": "被测参数名称",
   "page_param": false, "default_first": true, "pos": [270,60], "size": [240,34]},
  {"kind": "chart", "name": "趋势图", "query": 0, "x": ["时间"], "y": [{"col": "测量值"}],
   "filters": [
     {"col": "工序号", "op": "in", "param": "工序"},
     {"col": "被测参数名称", "op": "eq", "param": "参数"}
   ]}
]
```

- 控件 `query`/`pqinfo.src` 与被过滤图/表的 `qinfos.src` 相同；`col` 写该查询的输出列。
- `page_param:false`：不生成页面 ParamInfo，控件名直接作为 filter 占位符名（与样例 `params=[]` 一致）。
- 图/表 `filters[].param` 写控件元素名；单选用 `op:"eq"`（`op=1`），多选用 `op:"in"`（`op=9`、`b=['?{控件名}']`）。
- 产品从共享数据集取候选值，并在页面层过滤；不需要字典查询，也不担心先加载全量数据。
- `combo` 模板自带的「空」占位候选会在生成时清掉，`allowNull=false`，默认取 `pqinfo` 候选第一项（`default_first:false` 可关闭）。

需要把条件下推到 SQL 时，才用查询参数 `<NAME> … ?{NAME} … </NAME>` + `data.params`：

```jsonc
"data": {
  "sql": "select production_line as 产线 from t where 1=1 <LINE> and production_line = ?{LINE} </LINE>",
  "params": [{"name": "LINE", "dtype": 2}]
}
```

- 参数无值时整块消失；`?{NAME}` 由产品替换成带引号的字面量（别再自己加引号）。
- 多值下推时查询 ParamInfo 写 `multi:true`，SQL 用 `in ?{NAME}`；不要用 `(?{NAME}='全部' or 列=?{NAME})` 哨兵。
- 块前必须有 `where`（`where 1=1` 最省事）；页面打开时可能弹「参数」对话框要求填值。

### 画布筛选条（下拉/日期 + 查询按钮）

`"filter_bar": true` 时按「参考 `报告页面/发动机节拍详细数据.jar`」的配方生成筛选条页面：

```jsonc
{
  "filter_bar": true,
  "elements": [
    {"kind": "text", "name": "标题", "text": "…", "pos": [16,10], "size": [520,30]},
    {"kind": "barfilter", "filter": "filterlist", "name": "产线过滤", "col": "生产线",
     "title": "铸造产线", "pos": [16,56], "size": [236,34]},
    {"kind": "barfilter", "filter": "date", "name": "日期过滤", "col": "检测日期",
     "col_type": "date", "title": "检测日期", "pos": [516,56], "size": [236,34]},
    {"kind": "table", "name": "明细表", "pos": [16,104], "size": [1330,760], "columns": "all"}
  ],
  "commit": {"name": "查询", "label": "查 询", "pos": [770,56], "size": [88,34]}
}
```

要点：
- 页面标量自动写 `hasFilterArea=False / filterArea=1 / filterAreaSize=0 / commitType=-1`；
- 过滤器 `fqinfo.src` 与表格 `qinfos[0].src` 自动绑到同一个查询资产，`col` 用查询结果列名；
- 表格 `TableModel` 必须**没有** `exc`（`QDBModel.exclude()`），否则服务端不会把筛选并进 SQL；
  `make_table` 已修（改完 model 必须 `G.set_(node, "model", model)` 写回，否则静默失效）；
- 生成 → `import` 后在页面上选值再点「查 询」，`mysql-general.log` 里能看到
  `WHERE  `production_line` =  '铸造一线'`；
- 已知差异：筛选条形态的首屏表格要等一次「查 询」才出数（参考 jar 在本机同样如此）；要开页即有数请用参数化查询。

## 跨版本（10.x / 11.x）

页面文件的线格式带版本差异，工具里用「版本档（wire profile）」区分：

| 版本 | AssetRef 类索引 | AssetRef 尾部 | 说明 |
| --- | --- | --- | --- |
| 10.x | 670 | 无 | 本机 `10.2.5` 的导出格式，也是 `build` 目前产出的格式 |
| 11.x | 681 | 2 字节（样本恒为 `00 01`） | 工厂 `11.0.6b` 的导出格式 |

```python
from vdbi import g5io as G
G.set_version_profile("11.0")   # 读工厂样本；"10.2" 复位
```

`inspect` 会自动尝试两档并打印实际命中的档位（`wire profile: 11.0`）。
对工厂样本 `焊接.jar` 的全部 12 个条目（页面 / metaInfo / 主题 / 6 个表格样式）已做
**解析→重序列化逐字节一致**的回归（`tests/test_vdbi.py::VersionProfileTest`）。

**已确认**（用户在其工厂 11.0 站点实测）：用 10.2 导出的页面可以直接导入 11.0 并正常使用。
- `build` 仍产 **10.2 报告模板 jar**（旧流程）；
- **新页面默认用 `build11`**，产 **原生 11.0 资源部署包**（dashboard/query/connection 都是 11.0）；
- 11.0 档位同时用于 `inspect`/`clone`/`build11` 读写工厂样本。

兼容性是**单向**的：11.0 的服务端能读 10.2 的包（产品带 `g5/bc/dashboard/Dashboard3_1…10_2`
兼容层），反过来不行——用本机 10.2 的 `product.jar` 解析 11.0 的页面会直接
`ClassNotRegisterException: 类没有注册：“681”`。

## 已知边界

- **`build11` 是 11.0 原生 donor 构建**：donor 库来自工厂 11.0.6b 资源导出；换工厂/版本后跑
  `scripts/make_bihome11.py` 重建。当前支持文本 / 柱 / 折线 / 堆叠柱 / 饼 / 表格 / 画布筛选 /
  参数 / 查询按钮 / `filter_bar`；`image` 暂不支持。
- **`build11` 产物是资源部署包**：导入入口是「资源部署」，不是「报告模板」；未在工厂实测前
  不要承诺「一定可导入」。
- **10.2 `build` 只有 jar 模式是验证过的**：数据以快照形式写进页面，导入后即可看图，不再连库。
- **自动导入依赖桌面端的登录态**：`cli import` 用的是产品自己的 `ImportContext`/`ImportProc`
  RPC（`proc=9&req=818&action=importJar` → `importAsset`），在**桌面版**上服务端还要求存在
  「桌面登录」（`DesktopLoginMgr`，来自 `loginWithPwd` RPC 或自动登录文件）。传
  `--desktop-account/--desktop-password` 时，`cli import` 会在需要时自己调 `loginWithPwd`
  完成登录再重试（等价于点桌面客户端里的「登录」）：

  ```bash
  python3 -m vdbi.cli import out.jar --overwrite \
      --desktop-account "$VDBI_DESKTOP_ACCOUNT" --desktop-password "$VDBI_DESKTOP_PASSWORD"
  ```
  Web 版（工厂场景）没有这个限制，用的就是浏览器自己的会话。
- 「实时取数」模式已端到端验证：jar 里带 `Query-16897-<folder>/<name>` 条目，导入后服务端把它
  落成 `bihome/query/<folder>/<name>.sqry`，打开页面时由服务端用 JDBC 执行 SQL（见
  `docs/实时取数验证.md`）。前置条件只有一个：`connection` 指向的连接资产已经在服务端存在。
- 图表外观（配色、图例位置、坐标轴样式）目前沿用模板默认值；`ChartInfo` 的字段表还没有全部展开。
- **饼图（`mtype=528`）外观还没定型**：本机 10.2.5 的组件库里饼图都是「分组饼」（一个分组一张饼），
  生成的页面会渲染成「每个类别一个小饼」而不是一张扇形饼；柱/折线/面积/表格均已正常。
  工厂 11.x 的组件库更全，拿到那边的饼图组件模板后可以补上。
- 主题默认读仓库根 `theme.json`（见上）；10.2 可用 `.thm`、11.0 用 theme 资产文件（`themes/`）。

## 页面知识库（kb/）

`../kb/` 是从本机自带的 94 个页面 + 209 个组件统计出来的语料，回答「字段叫什么、什么类型、
常见取值」，不用每次翻示例：

```bash
cd vdbi_tool
python3 -m vdbi.cli learn   # 一条命令重采：fields.json + 页面目录 + 01..08 文档
```

- 工厂 95 个真实页面（vividime 11.0.6b）的实现逻辑知识库：[kb/factory/00-index.md](../kb/factory/00-index.md)
  （按 95 页实测统计：元素 / 图表 / 筛选参数 / 版式 / 查询资产 / 9 条照抄配方）
入口见 [kb/README.md](../kb/README.md)；`vdbi/kbdoc.py` 里的 `MTYPES`/`MOPT`/`AGG`
就是这份语料的浓缩常量，写 spec 时直接按它填。

---

## Agent skill（Claude Code / Codex 用）

从 [AGENTS.md](../AGENTS.md) 选择[报表生成](../.claude/skills/vividime-report/SKILL.md)或[逆向取证](../.claude/skills/vividime-learn/SKILL.md)入口。配置见[功能索引](../kb/README.md)，产物与验证见[项目文档](../docs/README.md)。

现有示例的分类索引：`../examples/README.md`（明细表 / 图表 / 筛选 / 参数 / 页签，含 ✅ 状态与截图）。
