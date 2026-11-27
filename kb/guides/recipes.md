# 配方（可直接复制改）

> 第 1 节起为本地 10.2 示例，表在 `vividime` 库，示例连接为
> `"connection": "___CONNECTION___/vividime/dataphin湖仓结果数据", "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1"`。
>
> 配方中的画布（1400/1600 宽）是早期示例；**新页面默认宽度 1920**，复制后按 1920 画布重排元素（表格/图表宽约 1888）。

## 0. 11.0 无 SQL 参数的过滤

### 图表固定过滤

下面的查询可直接执行。两个图可共用查询，在各自的 `filters` 中指定不同产线。生成该示例需要支持 `filters.value` 的生成器版本。示例表和连接按实际部署环境填写。

```json
{
  "name": "铸造一线检测量",
  "data": {
    "mode": "live",
    "name": "型砂检测记录",
    "connection": "新动力",
    "sql": "select production_line as `生产线`, inspection_type as `检测类型`, 1 as `检测次数` from ads_qos_sand_analysis",
    "columns": ["生产线", "检测类型", {"name": "检测次数", "logical": "number"}]
  },
  "elements": [
    {
      "kind": "chart", "chart": "bar", "name": "一线各类检测量",
      "pos": [16, 64], "size": [720, 380],
      "x": ["检测类型"], "y": [{"col": "检测次数", "agg": "sum", "color": "#2E75B6"}],
      "filters": [{"col": "生产线", "op": "eq", "value": "铸造一线"}]
    }
  ]
}
```

查询预览返回各产线的记录，图表按组件的固定条件只统计铸造一线。多选固定值用 `"op":"in","value":["铸造一线","铸造二线"]`。要筛选后重新计算指标，查询输出须保留相应筛选维度和可正确汇总的数据粒度。

### 页面上选择产线

沿用上面的查询，去掉图表固定产线的 `filters`，增加顶层 `"filter_bar": true` 并把以下两个元素加入 `elements`。筛选控件和图表绑定同一查询。多查询页面需给二者指定相同的 `query` 索引。

```json
[
  {"kind":"barfilter","filter":"filterlist","name":"产线过滤","label":"生产线",
   "col":"生产线","pos":[16,16],"size":[220,34]},
  {"kind":"barcommit","name":"查询","label":"查 询","pos":[252,16],"size":[88,34]}
]
```

按页面交互核对初次打开、选值提交和全选后的数据。日期选择可用 `barfilter` 的 `filter:"date"` 和匹配的 `col_type`，交付前按目标版本核对日期行为。

从动态 SQL 迁移时，先确认移除标签后查询仍保留业务条件和所需粒度，再删掉弃用的 `data.params` 和参数控件。改 SQL 后更换 `data.name`，重建 jar 并在 `NOTES.md` 记录变更。

## 1. 明细表 + 筛选条（过滤生效后 SQL 出现 WHERE）

```jsonc
{
  "name": "型砂分析-筛选", "size": [1400, 800], "user": "admin", "theme": "SYSTEM_CLASSIC_BLUE",
  "filter_bar": true,
  "data": {
    "mode": "live", "name": "型砂筛选查询X", "folder": "质量数据",
    "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
    "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
    "sql": "select `id` as `序号`, `production_line` as `生产线`, `inspection_type` as `检测类型`, `inspect_time` as `检测日期` from vividime.ads_qos_sand_analysis order by `inspect_time` desc",
    "columns": [{"name":"序号","logical":"string"},{"name":"生产线","logical":"string"},
                {"name":"检测类型","logical":"string"},{"name":"检测日期","logical":"date"}]
  },
  "elements": [
    {"kind":"text","name":"标题","text":"型砂分析","pos":[16,8],"size":[420,30],"font_size":18},
    {"kind":"barfilter","filter":"filterlist","name":"产线过滤","label":"铸造产线","col":"生产线","pos":[16,60],"size":[240,34]},
    {"kind":"barfilter","filter":"filterlist","name":"类型过滤","label":"检测类型","col":"检测类型","pos":[270,60],"size":[240,34]},
    {"kind":"barcommit","name":"查询","label":"查 询","pos":[524,60],"size":[88,34]},
    {"kind":"table","name":"明细表","pos":[16,110],"size":[1330,650],
     "columns":[{"col":"序号"},{"col":"生产线"},{"col":"检测类型"},{"col":"检测日期"}]}
  ]
}
```

验证：点「产线过滤」选值 → 点「查 询」→ general log 出现 `WHERE \`生产线\` = '铸造一线'`；页面行数随之减少。
注意：带筛选元素的页面**首屏可能空**（产品行为），点一次查询即出数。

## 2. 需要动态 SQL 时的参数化查询

```jsonc
"data": {
  "mode": "live", "name": "型砂参数查询X", "folder": "质量数据", …,
  "sql": "select `id` as `序号`, `inspection_type` as `检测类型`, `inspect_time` as `检测日期` from vividime.ads_qos_sand_analysis where 1=1 <STIME> and inspect_time >= ?{STIME} </STIME> <TYPE> and inspection_type = ?{TYPE} </TYPE> order by inspect_time desc",
  "columns": [ … ],
  "params": [{"name":"STIME","dtype":2},{"name":"TYPE","dtype":2}]
}
```
为必填参数提供可用默认值。可选参数为空时对应标签块会被省略，须检查剩余 SQL 完整、输出列稳定，并实测查询预览是否因参数未初始化而等待提交。

## 2.1 筛选控件与图/表共享数据集（11.0，推荐）

> 适用：下拉/多选控件和它过滤的图/表能用同一个查询取数。不要为筛选单独建字典查询。

```jsonc
"data": {
  "mode": "live", "name": "趋势查询X", "folder": "质量数据", …,
  "sql": "select `检测日期`, `工序号`, `机型号`, `模具号`, `被测参数名称`, `测量值` from … where 1=1"
},
"elements": [
  {"kind":"list","name":"工序","query":0,"col":"工序号","label":"工序号",
   "multi":true,"show_select_all":true,"page_param":false,"pos":[16,60],"size":[240,34]},
  {"kind":"combo","name":"参数","query":0,"col":"被测参数名称","label":"被测参数名称",
   "page_param":false,"default_first":true,"pos":[270,60],"size":[240,34]},
  {"kind":"chart","name":"趋势图","query":0,"x":["检测日期"],
   "y":[{"col":"测量值","color":"#2E75B6"}],
   "filters":[
     {"col":"工序号","op":"in","param":"工序"},
     {"col":"被测参数名称","op":"eq","param":"参数"}
   ]}
]
```

- 控件 `query`/`pqinfo.src` 与图/表 `qinfos.src` 相同；`col` 是查询输出列。
- 控件 `page_param:false`，不生成 ParamInfo；filter 的 `param` 写控件元素名。
- 多选 `op:"in"`（生成器写 `op=9`、`b=['?{控件名}']`）；单选 `op:"eq"`。
- 不写 SQL `<NAME>…</NAME>`，不建字典查询。详见 [filter-controls.md](filter-controls.md)。

## 2.2 11.0 紧凑详情页 + 级联筛选（用户优化样板）

> 证据：`C:\Users\yingwi\Desktop\铸造二-尺寸超差TopN.jar`（2026-11-26 用户手工优化，11.0.6b）。
> 与生成器旧版差异：删掉了页面标题/副标题/段标题，改用表/图自带标题；顶部控件放大并上移到 y=15；明细表分页；机型/模具级联。

版式（画布 1600 宽；新页面按 1920 重排，比例照搬）：

| 元素 | pos / size | 关键设置 |
| --- | --- | --- |
| 起始日期 / 结束日期 | `[20,15] 240×36`、`[276,15] 240×36` | `elem_dtype:13` 日期选择器 |
| 工序下拉 / 机型下拉 / 模具下拉 | `[532,15] 240×36`、`[788,15] 240×36`、`[1044,15] 240×36` | list 多选，`select_all:true` |
| 查询按钮 | 自动贴最后一个筛选控件右侧 → `[1300,15] 100×36` | `commitType=2` |
| 缸体明细表 | `[20,61] 1560×304` | `title:"缸体（FD01） · 超差明细"`、`paged:true`、`col_width:130` |
| 缸体 TOP 图 | `[20,377] 1560×323` | `title:"缸体 超差量 TOP20"` |
| 缸盖明细表 | `[20,712] 1560×318` | 同上，FD02 |
| 缸盖 TOP 图 | `[20,1040] 1560×320` | 同上 |

```jsonc
// 级联：机型的候选只保留已选工序；模具再叠机型号
{"kind":"list","name":"机型下拉","query":0,"col":"机型号","label":"机型号",
 "multi":true,"show_select_all":true,"select_all":true,"page_param":false,
 "filters":[{"col":"工序号","op":"in","param":"工序下拉"}],
 "pos":[788,15],"size":[240,36]},
{"kind":"list","name":"模具下拉","query":0,"col":"模具号","label":"模具号",
 "multi":true,"show_select_all":true,"select_all":true,"page_param":false,
 "filters":[{"col":"工序号","op":"in","param":"工序下拉"},
            {"col":"机型号","op":"in","param":"机型下拉"}],
 "pos":[1044,15],"size":[240,36]}

// 查询按钮：省略 pos/size 时默认 100×36，自动贴最后一个筛选控件右侧；
// 右侧放不下时自动换到该控件下方
"commit":{"name":"查询按钮","label":"查 询"}
// 明细表：标题在组件上，分页条，列宽 130
{"kind":"table","name":"缸体明细表","query":0,
 "title":"缸体（FD01） · 超差明细","paged":true,"col_width":130,
 "pos":[20,61],"size":[1560,304],"cols":["检测时间","工序号","机型号","模具号","铸造编号","被测参数名称","名义值","上限","下限","测量值","偏差","超差量"]}

// TOP 柱图：标题可见；颜色同时写进 cpattern（生成器已处理）
{"kind":"chart","chart":"bar","name":"缸体TOP图","query":1,
 "title":"缸体 超差量 TOP20","x":["铸造编号"],
 "y":[{"col":"超差量","color":"#357ABD"}],
 "pos":[20,377],"size":[1560,323],
 "filters":[{"col":"检测日期","op":"ge","param":"STIME"}, …]}
```

要点：
- **标准尺寸**：所有筛选控件 240×36；按钮 100×36，`pos` 省略时生成器会自动放在最后一个筛选控件右侧；右侧放不下时自动移到该控件下方。
- **不再放 `页面标题`/`副标题`/段标题文本**；表/图的 `title` 就是段落标题，少 4 个元素、少一层纵向占位。
- 表 `showTitle=true`（有 `title` 时生成器自动开），`paged=true`，`col_width=130`；`rtqinfo.aggregate` 与 `qinfos[0].aggregate` 同为 true。
- 图 `xtitle.visible=true`；`rttitle` 用 `x/y` 列名（`铸造编号/超差量`），不要 donor 的旧列名。
- 级联筛选只写控件 `model.filter`（不写 `filterMap0`）；`param` 是上游控件元素名。
- 列表控件 `select_all:true` 打开即全选；若要用户自己选，改成 `false`。候选值/`totalRows` 是运行时状态，不要写进 spec。
- 样板日期值是 `2026-11-01`（用户当时的状态）；**spec 的默认日期按业务数据范围填写**，不要照抄。

## 3. 多系列折线（按维度透视 + 每线配色）

```jsonc
"sql": "select date_format(stat_date,'%y%m') as `月份`,
        avg(case when bus_name='1#母线' then voltage end) as `母线1电压`,
        avg(case when bus_name='2#母线' then voltage end) as `母线2电压`
        from vividime.ads_qos_voltage_trend group by 1 order by 1",
"columns": [{"name":"月份","logical":"string"},{"name":"母线1电压","logical":"number"},{"name":"母线2电压","logical":"number"}]
```
```jsonc
{"kind":"chart","chart":"line","name":"电压趋势图","x":["月份"],
 "y":[{"col":"母线1电压","color":"#2E75B6"},{"col":"母线2电压","color":"#ED7D31"}]}
```
- `series` 传分组列名会崩，必须 SQL 透视。
- 图例目前不渲染；把「蓝 1#母线 · 橙 2#母线」写进标题。

## 4. 默认只渲染今天（不依赖页面默认值）

```sql
where date(t.ts) = curdate()
```
这是唯一稳定可靠的「默认今天」写法（日历控件没有默认值槽位，日期参数也不保证）。

## 5. 超限分色：超过阈值的那一段变红（推荐）

```sql
select date_format(t.ts,'%H:%i') as 时间,
  max(case when t.production_line='电控一线' and t.voltage<=235 then t.voltage end) as 一线正常,
  max(case when t.production_line='电控一线' and t.voltage> 235 then t.voltage end) as 一线超限,
  …（每条线一对）
from vividime.ads_qos_voltage_5min t
where date(t.ts)=curdate()
group by date_format(t.ts,'%H:%i') order by 1
```
```jsonc
"y":[{"col":"一线正常","color":"#2E86DE"},{"col":"一线超限","color":"#E74C3C"},
     {"col":"二线正常","color":"#27AE60"},{"col":"二线超限","color":"#E74C3C"}]
```
折线遇空值自动断开 ⇒ 红色只出现在超限区段。已实测的替代方案都不如它：
- 独立「超限」整线 → 三条线叠成红带，遮住电压；
- bar/point 标记 → 288 点高密度下铺满或只剩 1~2px；
- 常量阈值线（`235 as 阈值`）→ 可读，但只表达阈值位置，不标红数据段。

## 6. 交叉表 / 页签（进阶）

- 先把图表和表格写入顶层 `elements`，再用 `"tabs":[{"label":"页签1","elements":["趋势图","明细表"]}]` 指定所属页签。
- P111 的月份矩阵由 SQL 视图透视后交给普通明细表。原生交叉表行列维度、动态月份展开仍需独立验证。
