# 筛选控件与共享数据集（11.0）

> 结论：**筛选控件不需要单独的数据集/字典查询**。让控件和被过滤的图/表绑定同一个 Query 资产，页面元素 `filter` 直接引用控件名；候选值由产品从共享查询取 distinct，过滤在页面层完成。

## 1. 证据样本

样本：`C:\Users\yingwi\Desktop\下拉列表参数_控件与下拉参数_控件的区别 (1).jar`
SHA-256：`058D1CF438EDDB89975253F1AB9FA2D28828381C4ECF6788C750DCB13196CF29`（11.0.6b）

同一页 3 个元素：

| 元素 | 类 | 关键字段 |
| --- | --- | --- |
| `年份_下拉参数_控件` | `ComboParamElem` / `ComboParamModel` | `pqinfo.src = Query-16897 当月FTT`；`allowNull=false`；`defValAttrs{defalutSel:true}` |
| `年份_下拉列表参数_控件` | `ListParamElem` / `ListParamModel` | `pqinfo.src = 同一个 当月FTT`；`attrs{single:false, isShowSelectAll:true}`；`selectList.vals=[]` |
| `图表2` | `PivotElem` | `qinfos[0].src = 同一个 当月FTT`；`filter` 同时引用两个控件 |

页面 `Dashboard.params = []`。图表 `filter` 是 `#21`（AND）：

```text
#21
├─ #23 op=1  a=年度  b='?{年份_下拉参数_控件}'          // 单选：等值
└─ #23 op=9  a=年度  b=['?{年份_下拉列表参数_控件}']   // 多选：IN/数组
```

要点：**控件元素名就是 filter 占位符名**；没有独立页面 ParamInfo，也没有字典查询。

## 2. spec 写法（推荐）

```jsonc
"data": {
  "mode": "live",
  "sql": "select 时间, 工序号, 机型号, 模具号, 被测参数名称, 测量值 from t where …"
  // 不再为工序/机型/模具/参数建单独的字典查询
},
"elements": [
  {"kind": "list", "name": "工序", "query": 0, "col": "工序号", "label": "工序号",
   "multi": true, "show_select_all": true, "page_param": false,
   "pos": [16, 60], "size": [240, 34]},
  {"kind": "combo", "name": "参数", "query": 0, "col": "被测参数名称", "label": "被测参数名称",
   "page_param": false, "default_first": true, "pos": [270, 60], "size": [240, 34]},
  {"kind": "chart", "name": "趋势图", "query": 0, "x": ["时间"],
   "y": [{"col": "测量值"}],
   "filters": [
     {"col": "工序号", "op": "in", "param": "工序"},
     {"col": "被测参数名称", "op": "eq", "param": "参数"}
   ]}
]
```

规则：

1. 控件 `query` / `pqinfo.src` 与被过滤图/表的 `qinfos.src` **相同**。
2. 控件 `col` 写该查询的**输出列名**（不是源表列名）。
3. 控件加 `"page_param": false`：只作为 filter 占位符，不生成页面 ParamInfo。
4. 图/表 `filters[].param` 写**控件元素名**：
   - 单选：`{"col":"工序号","op":"eq","param":"工序"}`
   - 多选：`{"col":"工序号","op":"in","param":"工序"}`（生成器写 `op=9`、`b=['?{工序}']`）
5. 多选用 `kind:"list"`：`multi:true`、`show_select_all:true`；单选才用 `kind:"combo"`。
6. 查询 SQL 保持普通 `where`，不要写 `<NAME>…</NAME>`，也不要 `data.params`。

## 2.1 级联筛选（11.0 用户优化样板）

样本：`C:\Users\yingwi\Desktop\铸造二-尺寸超差TopN.jar`（2026-11-26 手工优化，11.0.6b）。三个 `ListParamModel` 共用查询 0，但候选互相收窄：

```jsonc
// 工序：全量候选
{"kind":"list","name":"工序下拉","query":0,"col":"工序号","multi":true,
 "select_all":true,"show_select_all":true,"page_param":false}

// 机型：只保留当前已选工序下的机型
{"kind":"list","name":"机型下拉","query":0,"col":"机型号","multi":true,
 "select_all":true,"show_select_all":true,"page_param":false,
 "filters":[{"col":"工序号","op":"in","param":"工序下拉"}]}

// 模具：工序 + 机型两级
{"kind":"list","name":"模具下拉","query":0,"col":"模具号","multi":true,
 "select_all":true,"show_select_all":true,"page_param":false,
 "filters":[{"col":"工序号","op":"in","param":"工序下拉"},
            {"col":"机型号","op":"in","param":"机型下拉"}]}
```

生成物里是控件 `model.filter`（`#23`/`#20`）：

```text
#20
├─ #23 op=9  a=工序号  b=['?{工序下拉}']
└─ #23 op=9  a=机型号  b=['?{机型下拉}']
```

规则：

- 级联只写**控件自己的 `filter`**（不写 `filterMap0`）；`param` 是上游控件元素名。
- 上游控件必须先声明；被级联的列必须在该控件绑定的查询输出里。
- 被级联控件的候选值来自「共享查询 + 上游 filter」；不要为它再建字典查询。
- 下游控件保存的值如果已不在新候选里，产品通常会清空/不过滤；需要在工厂验收一次。

## 3. 生成器行为

- `build_page` 遇到 `page_param:false` 时不生成该控件的 ParamInfo，也不加入 commit 参数表。
- `build_page` 仍会给控件生成 `model.id`，供 `attrs.submit` 等交互使用。
- `make_param` 把 `pqinfo.src` 指向 `query` 对应的资产，并改写 `pqinfo.value`/`label` 的列名。
- `filters` 的 `op:"in"` 落成 `op=9` + `b=['?{控件名}']`，与样本一致。
- `make_param` 会清掉 11.0 donor 的 `filter`、`selectList` 的「空」占位、`allowNull=true`。

## 4. 和“把条件下推到 SQL”的区别

11.0 工厂 `工装管理/模具管理/寿命管理` 还有另一种写法：查询 ParamInfo `multi=true` + SQL `<model_code> and t.model_code IN ?{model_code} </model_code>`。

| | 共享数据集 + 页面 filter（推荐） | SQL 参数下推 |
| --- | --- | --- |
| 过滤位置 | 页面/查询外层（产品执行 `SUB_QRY WHERE`） | 查询 SQL 内 |
| 控件候选 | 与被过滤图/表同一个 Query | 通常需要单独参数/字典来源 |
| 页面 ParamInfo | 控件 `page_param:false`，不需要 | 查询 `params[].multi=true` |
| 适用 | 控件和图/表共享一个数据集、页面级联动 | 需要把条件下推到数据库、或图/表不直接暴露数据集 |
| 风险 | 候选完整度受共享数据集范围限制 | 多值展开/空值 `IN ()` 依赖产品实现 |

**默认选共享数据集**；只有确实需要 SQL 下推时才用 `<...>` 可选块。

## 5. 多数据集页面的边界

一个控件只能绑定一个 `pqinfo.src`。如果同一组控件要过滤多个不同数据集的图/表：

- 绑定其中**主数据集**（数据最全、粒度最接近的那个）；其他图/表仍可用控件名 filter 复用同一组控件。
- 候选值只来自主数据集；其他数据集独有的维度值不会出现在下拉里。
- 如果要覆盖所有值，需要：
  1. 把多个数据集合并成一个宽数据集（推荐，但改动大）；或
  2. 每个区段放各自控件，分别绑定各自数据集；或
  3. 接受候选边界，并用「全选/空」展示全量。
- **不要**为了候选完整又倒回去建一个只给筛选用的字典数据集；这与共享数据集原则冲突。

## 6. 验收检查

结构检查：

- 控件 `pqinfo.src` == 目标图/表 `qinfos.src`。
- `Dashboard.params` 不包含筛选控件名（只有日期等真正页面参数）。
- 图/表 `filter` 的 `b` 是 `?{控件名}`；多选是数组 + `op=9`。
- 查询 SQL 没有 `?{OP_*}` 等筛选参数块。

运行时检查（需本地 BI 或工厂人工）：

- 打开页面，下拉候选能从共享数据集加载。
- 选 1 个/多个值后，图/表按 `IN` 过滤；其他图/表不受影响。
- 清空或「全选」时恢复全量。
- 看服务端 SQL：应出现外层 `WHERE 列 IN (...)`，而不是查询 SQL 文本被改写。

## 7. 已知限制

- 候选值是共享数据集绑定列的 distinct；数据集有 `line_code`/`chart_name` 等固定过滤时，候选也只覆盖该范围。
- 页面没有查询按钮时，依赖控件 `attrs.submit=true` 或产品默认自动提交；若工厂端不刷新，补 `commitType=2` 按钮。
- 「全选/空」最终生成的 SQL 以目标版本为准；若出现空 `IN ()`，优先调 `select_all` 或改用 `FIND_IN_SET`，不要恢复 `'全部'` 哨兵。
