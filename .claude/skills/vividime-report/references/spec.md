# spec 参考（vividime 报表页 JSON）

本文件主要描述 10.2 的 `build` 语法。11.0 的 `build11` 入口和差异见 [vdbi_tool README](../../../../vdbi_tool/README.md) 的「原生 11.0 资源部署包」。同名字段的参数与布局行为应以对应入口和验证记录为准。

一份 spec 描述一页报表：`data`（取数）+ `elements`（画布元素）+ 少量页面级开关。
生成器：`vdbi_tool/vdbi/build.py`；CLI：`python3 -m vdbi.cli build <spec> [-o out.jar]`。

```jsonc
{
  "name": "页面名（同时是 jar 内页面名与文件名，默认每次构建生成新页面目录）",
  "size": [1920, 1080],             // 画布尺寸：宽度默认 1920，高度按内容取 900~1080
  "user": "admin",
  "theme": "SYSTEM_CLASSIC_BLUE",
  "filter_bar": false,              // true = 顶部筛选条形态（见 §筛选）

  "data": { … },                    // 见 §data

  "elements": [ … ],                // 见 §元素
}
```

## data

```jsonc
"data": {
  "mode": "live",                   // live = 服务端查库（可能命中缓存）；snapshot = 内嵌快照
  "name": "唯一查询资产名",           // 改了 SQL 一定要改名！服务端不覆盖同名资产
  "folder": "质量数据",              // 资产树目录
  "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
  "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
  "sql": "select `id` as `序号`, … from vividime.some_table where 1=1 <DAY> and d = ?{DAY} </DAY>",
  "columns": [ {"name": "序号", "logical": "string"}, {"name": "电压", "logical": "number"} ],
  "params": [ {"name": "DAY", "dtype": 2} ]   // 可选；dtype 用 2（字符串），别用 12
}
```

- `columns[].type` 与 `logical` 均可声明类型（string、number、double、int、bool、date、timestamp）。日期在当前写端按时间戳编码。
- 多查询写在 `data.queries` 列表，每项含 `name/folder/sql/columns`，共用 `data.connection/connectionId`。元素的 `query: 0` 指向第一项。多查询使用 live 模式。
- 参数化可选块：`<NAME> … ?{NAME} … </NAME>`，值为空时整块消失；块前要有 `where 1=1`。
- 服务端会给参数值**自动加引号**，SQL 里不要再包引号。
- 多系列图：用 `case when` 透视成多列，而不是靠 `series`。

## 元素通用字段

| 字段 | 说明 |
|---|---|
| `kind` | `text` / `table` / `chart` / `filterlist` / `date` / `list` / `combo` / `textparam` / `barfilter` / `barcommit` |
| `name` | 页面内唯一；**不能与查询参数同名** |
| `pos`, `size` | `[x, y]`, `[w, h]` |
| `title` | 控件/图表标题 |

### text
```jsonc
{"kind":"text","name":"标题","text":"电压趋势","pos":[16,10],"size":[600,30]}
```
`text` 写入文字，字体、字号和颜色沿用组件模板。

### table
```jsonc
{"kind":"table","name":"明细表","pos":[16,104],"size":[1330,700],
 "cols":["序号","生产线"],   // 必须是查询输出列名，按列表顺序展示
 "col_width":110, "line_num":false}
```
也接受 `columns:[{"col":"序号"},{"name":"生产线"}]` 或 `columns:"all"`。统一列宽用 `col_width`。当前模板为滚动表，逐列 width、paged 和 fit_width 不提供可配置行为。

### chart
```jsonc
{"kind":"chart","chart":"line","name":"趋势图","title":"…","pos":[16,50],"size":[1360,700],
 "x":["时间"],
 "y":[{"col":"一线正常","color":"#2E86DE"},{"col":"一线超限","color":"#E74C3C"}],
 "tip": "可选：悬停文案"}
```
- `chart`：`line` / `bar` / `stack_bar` / `area` / `pie`。组合图使用 `chart:"bar"` 加 `series:[{"col":"产能","type":"bar"},{"col":"需求","type":"line"}]`，见 P111 样例。
- 每条 `y` 都给 `color`（不写会全部同色）。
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

### 筛选控件（`filter_bar: true` 时用）
```jsonc
{"kind":"barfilter","filter":"filterlist","name":"产线过滤","label":"铸造产线",
 "col":"生产线","pos":[16,60],"size":[240,34]}
{"kind":"barfilter","filter":"date","name":"日期过滤","label":"检测日期","col":"检测日期", …}
{"kind":"barcommit","name":"查询","label":"查 询","pos":[778,60],"size":[88,34]}
```
- `col` = **查询输出列名**（不是基表列名）。
- `filterlist` 的 attrs 固定：`drop/ignoreNull/isShowSelectAll/submit=true, single=false, dropRow=10`。
- `barcommit` 会写 `commitType=2`（提交）；页面级自动写 `filterArea=1 / hasFilterArea=false / commitType=-1`。

### 参数控件（`params` 非空时用）
```jsonc
{"kind":"combo","name":"产线参数","label":"铸造产线","param":"LINE","col":"生产线",
 "pos":[16,60],"size":[240,34],"default_first":true}
{"kind":"list","name":"类型参数","param":"TYPE","col":"检测类型","values":["砂型分析"], …}
{"kind":"textparam","name":"日期选择","param":"DAY","pos":[300,60],"size":[180,34],
 "value":"today"}
```
- 模板来自样例 jar 的默认样式（`vdbi/templates/param_*.bin`），只改 name/title/pos/size/src/列名/值。
- `default_first`：`defValAttrs.defalutSel=true` 且 `allowNull=false`，取候选第一项。
- `values`：固定候选列表（优先于查询列候选）；`value`/`default` 同时作为页面参数默认值。
- `keep_options:true`：`value` 只写页面参数默认值，不用它覆盖下拉候选；候选仍来自 `pqinfo` 绑定的查询列（查询须把默认值排在第一行）。

### 页签内按钮（`kind:"commit"`）
```jsonc
{"kind":"commit","name":"查询_页签","label":"查询","commit_type":2,
 "params":["neiwai3","gzcs3"],"pos":[1252,60],"size":[80,34]}
{"kind":"commit","name":"导出_页签","label":"导出","commit_type":5,
 "targets":["参数范围表_页签"],"pos":[1340,60],"size":[80,34]}
```
- `commit_type=2`：查询/刷新，`selectedOptions` = 列出的页面参数 `name→UID`；不写 `params` 表示全部参数。
- `commit_type=5`：导出，`selectedOptions` = 目标元素模型 UUID→元素名；`targets` 必须在按钮之前已创建。
- 按钮可作为普通元素放进页签分组，实现每个页签独立的查询/导出。

## 其他页面级开关（`filter_bar` 之外）

| 键 | 效果 |
|---|---|
| `tabs: [{label:"一线", elements:["趋势图","明细表"]}]` | 页签按名称引用顶层元素，CLI 生成 TabElem 与分组容器（见 P111） |
| `size` | 设置画布宽高 |

## 生成物

- `build` 产出 jar：`metaInfo` + `Dashboard-16640-__template__/<page_id>/<name>` + 查询资产条目。
- `import --overwrite`：把 jar 上传到 BI，落盘到 `<bihome>/dashboard/__template__/<page_id>/`；**只新增 page_id 目录，不复用旧 id，也不清理旧目录**。
- 一次 build 对应一个 query uuid：build 后必须 import，否则页面引用的 assetId 未注册 → 空表。
