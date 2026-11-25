# 配方（可直接复制改）

> 第 1 节起为本地 10.2 示例，表在 `vividime` 库，示例连接为
> `"connection": "___CONNECTION___/vividime/dataphin湖仓结果数据", "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1"`。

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
