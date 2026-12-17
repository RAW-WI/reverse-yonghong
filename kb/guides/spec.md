# spec 参考（vividime 报表页 JSON）

本文件主要描述 10.2 的 `build` 语法。11.0 的 `build11` 入口和差异见 [vdbi_tool README](../../vdbi_tool/README.md) 的「原生 11.0 资源部署包」。同名字段的参数与布局行为应以对应入口和验证记录为准。

一份 spec 描述一页报表：`data`（取数）+ `elements`（画布元素）+ 少量页面级开关。
生成器：`vdbi_tool/vdbi/build.py`；CLI：`python3 -m vdbi.cli build <spec> [-o out.jar]`。

```jsonc
{
  "name": "页面名（同时是 jar 内页面名与文件名，默认每次构建生成新页面目录）",
  "size": [1920, 1080],             // 画布尺寸：宽度默认 1920，高度按内容取 900~1080
  "user": "admin",
  // theme 可省：默认取仓库根 theme.json 的 local 节（见「主题配置」）
  "filter_bar": false,              // true = 顶部筛选条形态（见 §筛选）

  "data": { … },                    // 见 §data

  "elements": [ … ],                // 见 §元素
}
```

## 执行环境与环境目录（固定规则）

`env` 声明这份 spec 面向哪个执行环境（可省，由构建 profile 推导）；

```jsonc
{
  "env": "本地",                 // "本地"（10.2 本地 vividimeDesktop / 本地服务）| "工厂"（11.0 长安工厂平台）
  "board": "能源动力",           // 指标所属板块
  "indicator": "母线电压",       // 指标名称
  "resource_folder": "外部导入/本地/能源动力/母线电压_20261217"   // 可省，缺省自动生成
}
```

- 目录固定为 `外部导入/<本地|工厂>/<板块>/<指标名称>_<yyyymmdd>`；`build` → 本地（10.2 页面 id 以 `本地_` 开头），`build11` → 工厂（11.0 资源包）。
- 别名：local/本地/10/10.2 → 本地，factory/工厂/11/11.0 → 工厂；`spec.env` 与 profile 冲突会抛 `ValueError`。
- 显式写的 `resource_folder` 缺少环境层会被自动补成当前环境；写成另一个环境或不在 `外部导入/` 下会直接报错（本地与工厂产物不得同目录混放）。

## 主题配置（theme.json）

仓库根目录的 `theme.json` 是**项目默认主题**——所有不写 `theme` 的 spec 都用它，因此同一项目里生成的页面
默认主题一致（规格、代码、模板都不需要逐个写主题）：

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

- `local` → 10.2 `build`；`factory` → 11.0 `build11`。每节也可以直接写字符串（local 即 themeId，factory 即 themePath）。
- `themeFile` 相对 `theme.json` 所在目录：10.2 是 `.thm`（zlib 压缩的 theme 条目），11.0 是 Theme-17408 主题资产原始字节。
  11.0 不给 `themeFile` 时沿用 donor 的主题资产；`themePath` 决定输出 jar 里的 `Theme-17408-<themePath>` 条目名。
- 优先级：`spec.theme`（显式写了才覆盖） > `theme.json` > 内置默认（10.2 `SYSTEM_CLASSIC_BLUE`）。
- 查看生效配置：`python3 -m vdbi.cli theme`（`--json` 机器可读）；临时换一套主题：`VDBI_THEME_CONFIG=<另一个 theme.json>`。
- 仓库自带主题资产在 `themes/`（`Classic Blue.thm` 10.2；`新动力可视化项目.theme` 11.0，取自工厂导出）。
- 注意：10.2 只改 themeId（+ uniqueTheme 覆盖）**肉眼可能看不出变化**（很多元素的颜色来自模板里显式 fmt）；
  11.0 的 `themeId` + `themePath` + `themeFile` 是完整生效路径。

## data

```jsonc
"data": {
  "mode": "live",                   // live = 服务端查库（可能命中缓存）；snapshot = 内嵌快照
  "name": "唯一查询资产名",           // 改了 SQL 一定要改名！服务端不覆盖同名资产
  "folder": "质量数据",              // 资产树目录
  "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
  "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
  "sql": "select `id` as `序号`, `voltage` as `电压` from vividime.some_table",
  "columns": [ {"name": "序号", "logical": "int"}, {"name": "电压", "logical": "number"} ]
  // 只有需要动态 SQL 时才加："params": [ {"name": "DAY", "dtype": 2} ]（dtype 用 2，别用 12）
}
```

- `columns[].type` 与 `logical` 均可声明类型（string、number、double、int、bool、date、timestamp）。11.0 写端 `date` 编码为 dtype 13 / db_type 91，`timestamp` 为 12 / 93；日期过滤列必须是 `date`，SQL 用 `cast(... as date)`。
- 多查询写在 `data.queries` 列表，每项含 `name/folder/sql/columns`，共用 `data.connection/connectionId`。元素的 `query: 0` 指向第一项。多查询使用 live 模式。
- 需要动态 SQL 时，才声明查询的 `params:[{"name":"NAME","dtype":2}]`。可选块 `<NAME> and … = ?{NAME} </NAME>` 为空时整块消失，块前保留有效的 `WHERE`（如 `where 1=1`）。
- 筛选控件与被过滤图/表**共享同一查询数据集**时，不要建字典查询、也不要写 SQL 参数：控件 `query` 指向该数据集，元素 `filters` 用控件名，见下方参数控件。
- 需要把条件下推到 SQL 时，才用查询参数 `<NAME> … ?{NAME} … </NAME>`；多值参数查询 ParamInfo 写 `multi:true`。
- 服务端会给参数值**自动加引号**，SQL 里不要再包引号。
- 多系列图：用 `case when` 透视成多列，而不是靠 `series`。

## 元素通用字段

| 字段 | 说明 |
|---|---|
| `kind` | `text` / `table` / `chart` / `filterlist` / `date` / `list` / `combo` / `textparam` / `dateparam` / `barfilter` / `barcommit` |
| `name` | 页面内唯一；10.2 页面 ParamInfo 模式下不能与查询参数同名；11.0 用控件名直接引用 `?{控件名}` 时（日期/共享数据集筛选），控件名就是占位符名，不建同名页面 ParamInfo |
| `pos`, `size` | `[x, y]`, `[w, h]` |
| `title` | 控件/图表标题 |

### text
```jsonc
{"kind":"text","name":"标题","text":"电压趋势","pos":[16,10],"size":[600,30]}
```
`text` 写入文字，字体、字号和颜色沿用组件模板。

### table
```jsonc
{"kind":"table","name":"明细表","title":"缸体（FD01） · 超差明细",
 "pos":[16,104],"size":[1330,700],
 "cols":["序号","生产线"],   // 必须是查询输出列名，按列表顺序展示
 "col_width":130, "paged":true, "rows_per_page":100, "line_num":false}
```
也接受 `columns:[{"col":"序号"},{"name":"生产线"}]` 或 `columns:"all"`。`title` 会打开表头（`showTitle=true`）；`build11` 的 `paged` 默认 `true`（分页条，工厂 84/95），10.2 `build` 默认 `false`；显式 `paged:false` 才用单表滚动。`pageScrollType=0` + `fitWidth=false` 保留横向滚动。生成器把 `fmts.dFormatArray[].alignAndWrap` 统一写 `5`（内容/表头/标题居中）。

### chart
```jsonc
{"kind":"chart","chart":"line","name":"趋势图","title":"…","pos":[16,50],"size":[1360,700],
 "x":["时间"],
 "y":[{"col":"一线正常","color":"#2E86DE"},{"col":"一线超限","color":"#E74C3C"}],
 "tip": "可选：悬停文案"}
```
- `chart`：`line` / `bar` / `stack_bar` / `area` / `pie`。组合图使用 `chart:"bar"` 加 `series:[{"col":"产能","type":"bar"},{"col":"需求","type":"line"}]`，见 P111 样例；交付前逐系列核对标记和预览（曾有折线系列沿用柱形类型的反例），见[组合图与双轴](../11-报表功能研究.md#组合图与双轴)。
- 每条 `y` 都给 `color`（不写会全部同色）。生成器同时写 `DefColorGuide.color` 和 `cpattern.color/rtcolor`，避免两套颜色槽不一致。
- 有 `title` 时生成器打开 `cinfo.xtitle.visible`，并写 `rttitle` = `x/y` 列名（如 `铸造编号/超差量`）；`rttitle` 也可在 spec 里显式覆盖。没有 `title` 时标题隐藏。
- 图例默认不显示标题（`LegendsOpt` 不写 `title` 字段）；图例本身仍可见。
- x 轴分类 >12 且标签 >4 字符会被截断（`2025-12` → `26-…`）；用 `%y%m`、`%H:%i` 这类短标签。

**组合图（vividime 11.0，`build11`）**
```jsonc
{"kind":"chart","chart":"bar","name":"…","x":["参数范围"],
 "series":[
   {"col":"单缺陷数","type":"bar","label":"单缺陷数","color":"#C23531","axis":"primary"},
   {"col":"单缺陷率","type":"line","label":"单缺陷率","color":"#D48265","axis":"secondary"}],
 "title":"…"}
```
- `series[].type`：`bar` / `line` / `point`；加 `stack:true` 变堆叠柱。
- `series[].axis`：`primary`（左轴，`aopt.ptype=-1`）/ `secondary`（右轴，`-2`）；不写默认左轴。
- 柱默认**分组**（`stackValues=false`），不会把同图多柱叠起来。
- 标题写入 `cinfo.xtitle`；Y 轴单位标题当前不写入。

### 图表或表格自己的过滤

```json
"filters": [
  {"col":"生产线","op":"in","value":["铸造一线","铸造二线"]},
  {"col":"检测次数","op":"gt","value":0}
]
```

- `col` 写元素绑定查询的输出别名。多条条件按 AND 合并，作用范围是当前图表或表格。
- 简单比较使用 `eq`（默认）、`in`、`gt`、`ge`、`lt`、`le`。`value` 支持与输出列匹配的字符串、整数或数字，`in` 使用非空数组。闭区间用 `ge` 和 `le` 两条条件。
- 当前生成器的 `ne`、`like`、`contains` 别名与原生语义有偏差。使用前核对[图表过滤运算符](../10-控件对照实验.md#图表过滤运算符)中的编码和支持情况。
- 条件值按固定 `value` 或参数引用 `param` 二选一。需要参数引用时须提供参数的来源和首屏取值。固定值会写入永洪的 `filter` / `filterMap0`，无需查询参数。

### 页面筛选控件（`filter_bar: true`）
```jsonc
{"kind":"barfilter","filter":"filterlist","name":"产线过滤","label":"铸造产线",
 "col":"生产线","pos":[16,60],"size":[240,34]}
{"kind":"barfilter","filter":"date","name":"日期过滤","label":"检测日期","col":"检测日期", …}
{"kind":"barcommit","name":"查询","label":"查 询","pos":[778,60],"size":[88,34]}
```
- `col` = **查询输出列名**（不是基表列名）。
- **标准尺寸**：筛选控件默认 240×36；查询按钮默认 100×36。按钮不写 `pos` 时生成器自动放在最后一个筛选控件右侧（间距 16），右侧超出画布就移到该控件下方。
- `filterlist` 的 attrs 固定：`drop/ignoreNull/isShowSelectAll/submit=true, single=false, dropRow=10`。
- `barcommit` 会写 `commitType=2`（提交）；页面级自动写 `filterArea=1 / hasFilterArea=false / commitType=-1`。
- 无参数的页面筛选使用上面的 `barfilter` 写法。当前生成器在 `filter_bar` 关闭时会为普通 `kind:"filterlist"` 或 `kind:"date"` 登记页面参数。

### 参数控件（`params` 非空时用）
```jsonc
// 推荐：筛选控件与被过滤图/表共用 query 0，不建字典查询、不写 SQL 参数
{"kind":"list","name":"产线","query":0,"col":"生产线","label":"产线",
 "multi":true,"show_select_all":true,"select_all":true,"page_param":false,
 "pos":[16,60],"size":[240,34]}          // 多选，带全选，默认全选
{"kind":"combo","name":"类型","query":0,"col":"检测类型","label":"检测类型",
 "page_param":false,"default_first":true,
 "pos":[16,100],"size":[240,34]}         // 单选，默认第一项
// 级联：候选只保留上游控件当前值
{"kind":"list","name":"机型","query":0,"col":"机型号","label":"机型号",
 "multi":true,"select_all":true,"page_param":false,
 "filters":[{"col":"工序号","op":"in","param":"产线"}],
 "pos":[16,140],"size":[240,34]}
{"kind":"textparam","name":"日期选择","param":"DAY","pos":[300,60],"size":[180,34],
 "value":"today"}
// 日期选择器（推荐直接引用元素名，不建页面 ParamInfo）：
// {"kind":"textparam","name":"STIME","label":"起始日期","value":"2025-01-01",
//  "elem_dtype":13,"page_param":false,"pos":[300,60],"size":[180,34]}
// 图/表上 filter：{"col":"检测日期","op":"ge","param":"STIME"}
// 普通文本框仍是 {"kind":"textparam", … ,"finput":0}
// 图/表上用控件名过滤
{"kind":"chart","name":"图","query":0, …,
 "filters":[{"col":"产线","op":"in","param":"产线"},
            {"col":"检测类型","op":"eq","param":"类型"}]}
```
- 模板来自样例 jar 的默认样式（`vdbi/templates/param_*.bin`），只改 name/title/pos/size/src/列名/值。
- `textparam` 的控件类型由 `elem_dtype`/`finput` 决定：`elem_dtype:13` = 日期选择器（`TextParamModel.dtype=13` + `DateInput.type=13` + `def1`）；`12`=时间戳、`14`=时间、`2`=字符串；`finput:0` = 纯文本框（dtype=2，删 `fInput/def1/dateLevel`）。详见 [../14-文本参数控件类型.md](../14-文本参数控件类型.md)。日期控件绑定的输出列必须声明 `type:"date"`，SQL 用 `cast(... as date)`，不要输出 `substr` 字符串。

### 日期控件（避免被生成为文本框）

要「点击选日期」用下面两种写法之一，生成器会强制写成 `TextParamModel.dtype=13` + `DateInput.type=13`：

```json
{"kind":"dateparam","name":"DAY","label":"日期","value":"","col":"检测日期","page_param":false,"pos":[300,60],"size":[180,34]}
// 等价的显式写法：
{"kind":"textparam","name":"DAY","label":"日期","elem_dtype":13,"page_param":false,"col":"检测日期","value":""}
```

- `dateparam` 是 `textparam` 的日期别名，生成器自动补 `elem_dtype:13`，不会再出文本框。
- 用 `textparam` 时，如果 `col` 绑定的输出列类型是 `date`、又没有写 `elem_dtype`，会**自动推断为 13**（`timestamp/datetime`→12、`time`→14、其它→12）。
- 日期控件同时写 `elem_dtype:13` 和 `finput:0` 会直接报错（`finput:0` 是纯文本框，两者互斥）。
- 作为查询占位符的日期参数要 `page_param:false`，元素 `name` 就是 `?{NAME}` 的名字，列声明 `type:"date"`、SQL 用 `cast(... as date)`。

- `combo` = `ComboParamModel` **单选**；`list` = `ListParamModel` **多选**（`attrs.single=false`）。
- **共享数据集模式（推荐）**：控件 `query`/`pqinfo.src` 与被过滤图/表的 `qinfos.src` 相同；`col` 写该查询的输出列；控件加 `page_param:false`；图/表 `filters[].param` 写控件元素名。单选用 `op:"eq"`，多选用 `op:"in"`（生成器写 `op=9`、`b=['?{控件名}']`）。详见 [filter-controls.md](filter-controls.md)。
- 这样产品会从同一个数据集取候选值，并在页面层过滤，不需要字典查询，也不担心先加载全量数据。
- `show_select_all`（默认 true）：`attrs.isShowSelectAll`，显示「全选」；`select_all`：默认全选态（`attrs.isSelectAll=true`，打开即全部候选项选中；一般留空/`false` 即不过滤）。
- 控件也可以带 `filters:[{col,op,param}]` 做级联候选：条件写进控件的 `model.filter`（不写 `filterMap0`），`param` 是上游控件元素名。
- `combo` 的 donor「空」占位候选会被清掉（`selectList=[]`、`allowNull=false`），默认取 `pqinfo` 第一项；`default_first:false` 可关闭默认选中。
- `values`：固定候选列表；`value`/`default` 作为页面参数默认值（仅 `page_param` 不为 false 时）。
- `keep_options:true`：`value` 只写页面参数默认值，不用它覆盖候选；候选仍来自 `pqinfo`。
- 需要把过滤下推到 SQL 时才用 `<NAME> … ?{NAME} … </NAME>` + 查询 `params[].multi`。

### 页签内按钮（`kind:"commit"`）
```jsonc
{"kind":"commit","name":"查询_页签","label":"查询","commit_type":2,
 "params":["neiwai3","gzcs3"],"pos":[1252,60],"size":[100,36]}
{"kind":"commit","name":"导出_页签","label":"导出","commit_type":5,
 "targets":["参数范围表_页签"],"pos":[1364,60],"size":[100,36]}
```
- `commit_type=2`：查询/刷新，`selectedOptions` = 列出的页面参数 `name→UID`；不写 `params` 表示全部参数。
- `commit_type=5`：导出，`selectedOptions` = 目标元素模型 UUID→元素名；`targets` 必须在按钮之前已创建。
- 按钮可作为普通元素放进页签分组，实现每个页签独立的查询/导出；默认尺寸 100×36。

## 其他页面级开关（`filter_bar` 之外）

| 键 | 效果 |
|---|---|
| `tabs: [{label:"一线", elements:["趋势图","明细表"]}]` | 页签按名称引用顶层元素，CLI 生成 TabElem 与分组容器（见 P111）；默认 `dir=0`/`tabStyle=0`/`left=0`/`top=0`（标签顶部左侧），可用 `tab_dir`/`tab_style` 覆盖 |
| `size` | 设置画布宽高 |

## 生成物

- `build` 产出 jar：`metaInfo` + `Dashboard-16640-__template__/<page_id>/<name>` + 查询资产条目。
- `import --overwrite`：把 jar 上传到 BI，落盘到 `<bihome>/dashboard/__template__/<page_id>/`；**只新增 page_id 目录，不复用旧 id，也不清理旧目录**。
- 一次 build 对应一个 query uuid：build 后必须 import，否则页面引用的 assetId 未注册 → 空表。
