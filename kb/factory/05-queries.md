# 05 · 查询资产与 spec 映射

> 本文统计基于模板导出样本。资源部署包有查询资产和连接，且需要另外跟踪字符串形式的页面跳转目标，见 [工艺节拍资源包实例](07-资源部署工艺节拍.md)。

口径：`page_records[].refs`（页面节点全部 AssetRef）+ `/tmp/fac/queries.json`（322 个内嵌 `.eqry` 解码结果）。

## 1. AssetRef 类型分布

| type | 语义（`docs/逆向报告.md:104-105`） | 页数 | 次数/去重路径 | 典型 path |
|---|---|---|---|---|
| `17408` | 主题 Theme | **95/95** | 95 / 94 | `system/Classic Blue`（2 页复用） |
| `16902` | **页面内嵌查询快照**（随 jar 走） | **94/95** | **738 / 161** | `Dashboard/__template__/工位节拍`33、`工废总览`25、`单台刀具成本表-V2`20 |
| `16903` | 数据库连接 | 39 | 54 / 2 | `___CONNECTION___/S2-按项目/S2-P010…/永洪填报`47、`…/新动力`7 |
| `16897` | **服务端查询资产**（外部引用） | 33 | 79 / 40 | `D2-按项目/…/产能规划/…/产能匹配分析` |
| `16640` | 报告页面（跳转目标） | 33 | 73 / 32 | `…/组件/P计划产能分析-发动机-弹窗-导入` |
| `16905` | 组件/公共资产 | 13 | 20 / 16 | `重庆长安/工装管理/模具管理/寿命管理-机型` |
| `16910` / `16904` | 未确认 | 2 / 1 | 3 / 1 | 样本不足 |

**每页 distinct ref 数**：1→1 页、2→5、3→**36**、4→12、5→9、6→10、7→6、8→2、9→3、10→2、11→4、12→2、13/16/17 各 1 → 最常见「主题+3 查询」=4 条（36 页）；738 次引用/161 路径 = **同一查询被多元素共用**（每图/每过滤器/每按钮各持一条 ref，指向同一 `Dashboard/__template__/<查询名>`）。

## 2. 每页查询数

| 查询数 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 13 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 页数 | 1 | 32 | 11 | 19 | 9 | 5 | 4 | 3 | 2 | 5 | 2 | 1 | 1 |

平均 **3.4 个/页**；只 1 个查询的 32 页（小单据/弹窗），最多 13 个（`工装管理/模具管理/寿命管理`）。
热门查询名（跨页复用）：`需求表`6、`工位节拍`6、`工艺技术管理-工艺节拍-机加-总览-1`5、`业务成本-发动机-刀辅具3/4/5`各5、`人员定额`4、`工废总览`4、`项目管理`4。
命名 = 业务对象中文名，不带前缀；我方 `data.name` 照此风格但**必须唯一**。

## 3. 内嵌查询 `.eqry` 解剖（322 个）

**不在** `Query-*` 顶层条目（95 jar 的 `query_entries` 全 0），而在页面节点 `qryRoot`（`g5.common.rep.info.InfoFolder`）：
`qryRoot → Element → Dashboard → __template__ → "<查询名>.eqry"`（`g5.rep.info.InfoFile{data:[int], changeTS}`）。

解码：`b = bytes([x&0xFF for x in data])`（前两字节 `78 9c` = zlib）→ `G.parse_data(zlib.decompress(b))` → `G.to_py`。

| 顶层键 | 实测 | 说明 |
|---|---|---|
| `ver`/`releaseVer` | 11.0 / 11.0.6b | 与页面一致 |
| `params` | **全空** | 快照无 SQL 参数（参数在页面元素上） |
| `props` | `{__class__: AssetProps, id: uuid}` | 资产 id |
| `bcols` | `#8{name, view?, dtype, db_type, dim, stype, showType, isAdvance, dlvl}` | 3532 列 |
| `scols` / `srows` | 67 / 5000 | 选择列、快照行上限 |
| `G5_COL_<列名>` | 数组 | **数据本体在 jar 里** |
| `aggrCols`/`indicatorCols` | 0 / 0 | 不预聚合 |

**结论：`.eqry` 无 SQL 文本、无连接名、无 ref** → 工厂导出的是「结果快照 + 列定义」，**无法还原原始 SQL**，只能看输出列名/别名/类型。

## 4. 列特征（3532 列，工厂 SQL 的间接证据）

- 中文列名 **1182**（33%），其余英文（`line_name`、`tool_month`、`stat_type`）。
- 带 `view`（中文别名）**1515（43%）** → SQL 里大量 `as 中文别名`，仍有 57% 直接暴露英文列名。
- distinct 列名 1455（平均每名 2.4 个查询复用）→ **一个查询被多页共享**。

| dtype | 个数 | 含义 | 常见 db_type |
|---|---|---|---|
| 2 | 1996 | 字符串 | 1、12、None、-9、-1 |
| 5 / 10 | 723 / 337 | 数值 | 3、2、None、8 / None、4 |
| 12 | 211 | 时间戳 | 93 |
| 11 | 164 | 整数 | -5 |
| 13 | 77 | **日期**（「年月」等，无 db_type） | None、91 |
| 9 / 20 / 4 | 18 / 4 / 2 | 层级序号 / blob 文件 / float | -6 / 2004（view=文件上传）/ 7 |

每查询列数：10 列 33、3 列 33、5 列 29、9 列 26、4 列 24、11 列 22 → **窄表（3~10 列）**，符合「显式列」原则。

## 5. 两种数据模式

| | 工厂（16902 快照） | 我方工厂交付约定（显式 live） |
|---|---|---|
| jar 里有数据 | 有（`G5_COL_*`+`srows`） | 无，只有 SQL |
| 导入后要连库 | 不用 | 必须绑连接 |
| 能改 SQL | 不能（无 SQL） | 能 |
| spec 写法 | `"mode":"snapshot"` | `"mode":"live"` |

33 页另引 `16897`（服务端查询）→ **这是工厂唯一保留 live 语义的地方**，导入后指向库里已有查询。

## 6. 工厂 ↔ spec 映射表

| 工厂（jar 内） | 我方 spec | 说明 |
|---|---|---|
| `metaInfo.size` | `size:[w,h]` | 高 ≈ 内容底边 + 16 |
| `elems{name: Elem}` | `elements[]` | 容器摊平，name 可留中文流水号 |
| `qryRoot/…/<名>.eqry`(16902) | `data{name,sql,columns}` + `mode` | 快照→`snapshot`，重建 SQL→`live` |
| `bcols[].name` / `.view` | `data.columns[].name` / `logical` | name 用**输出列名**；dtype 2→string、5/10/11/4→number、13→date |
| `params`（空） | 简单组件过滤可省略 `data.params` | 动态 SQL 按需声明 `data.params[{name,dtype:2}]` |
| `16903` 连接 | `data.connection` + `connectionId` | 工厂 `永洪填报`/`新动力` |
| `17408` 主题 | `theme` | 工厂 94 个不同主题 |
| `17920` TableStyle(`CUSTOM_9D84450F`) | 无（生成器内置） | 113/115 表用同一自定义样式 |
| `model.filter` / `filterMap0` | 组件的 `filters` | 节点和运算符见[图表过滤运算符](../10-控件对照实验.md#图表过滤运算符) |
| `?{NAME}`(841) | `?{NAME}` + `<NAME>…</NAME>` | dtype 用 2 |
| `CommitElem commitType=2` | `barcommit`/`commit` | 触发刷新 |
| `links`(→16640) / `interactions`(28) | 无对应 | 生成器不支持页跳转/联动，交付时 BI 里手配或不实现 |

## 7. 写 `data` 的推荐写法

```jsonc
"data": {"mode":"live","name":"产能明细-2024","folder":"工艺管理/产能规划",
 "connection":"___CONNECTION___/工厂/永洪填报","connectionId":"<导入后绑定>",
 "sql":"select `line_name` as `产线`, `stat_type` as `统计类型`, sum(`qty`) as `数量`
        from vividime.capacity_detail where 1=1 <LINE> and `line_name` = ?{LINE} </LINE>
        group by `line_name`, `stat_type`",
 "columns":[{"name":"产线","logical":"string"},{"name":"统计类型","logical":"string"},{"name":"数量","logical":"number"}],
 "params":[{"name":"LINE","dtype":2}]}
```

**坑**：①列名与 SQL 别名逐字一致（工厂 `#8.name` 是输出列名、`view` 才是别名）；②中文别名在 MySQL 里加反引号；③生成器使用不同的控件名，通过 `param` 指向查询参数名；④`snapshot` 能导入但改数要重导 jar，会变的报表一律 `live`；⑤工厂多选过滤用数组 `["?{产线}"]`（op 9/12，109 个），我方不支持多选透传 → SQL 里用 `find_in_set` 绕开。
