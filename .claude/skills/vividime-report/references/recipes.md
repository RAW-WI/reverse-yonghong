# 配方（可直接复制改）

> 所有配方都假定：表在 `vividime` 库、连接写死为
> `"connection": "___CONNECTION___/vividime/dataphin湖仓结果数据", "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1"`。
>
> 配方中的画布（1400/1600 宽）是早期示例；**新页面默认宽度 1920**，复制后按 1920 画布重排元素（表格/图表宽约 1888）。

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

## 2. 参数化查询（`?{NAME}` + 参数对话框）

```jsonc
"data": {
  "mode": "live", "name": "型砂参数查询X", "folder": "质量数据", …,
  "sql": "select `id` as `序号`, `inspection_type` as `检测类型`, `inspect_time` as `检测日期` from vividime.ads_qos_sand_analysis where 1=1 <STIME> and inspect_time >= ?{STIME} </STIME> <TYPE> and inspection_type = ?{TYPE} </TYPE> order by inspect_time desc",
  "columns": [ … ],
  "params": [{"name":"STIME","dtype":2},{"name":"TYPE","dtype":2}]
}
```
页面打开时产品会弹「参数」对话框，填完点确定即按参数过滤。参数值为空 → 对应块消失。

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
