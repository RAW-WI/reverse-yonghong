# 01 · 元素类型与字段骨架

口径：`page_records[].elements`（外层类 = `g5.db.elem.XxxElem`）+ `/tmp/fac/deep.json` 里 `model`（= `g5.db.model.XxxModel`）键频。

## 1. 22 类元素使用统计

| 类 | 元素数 | 页数 | 占全部 |
|---|---|---|---|
| `CommitElem` | 275 | 79 | 27% |
| `ChartElem` | 175 | 48 | 17% |
| `EmptyElem` | 77 | 50 | 8% |
| `ComboParamElem` | 63 | 22 | 6% |
| `TextParamElem` | 57 | 25 | 6% |
| `FilterListElem` | 56 | 24 | 5% |
| `FormTableElem` | 53 | 38 | 5% |
| `TextElem` | 51 | 20 | 5% |
| `CardGroupElem` | 41 | 15 | 4% |
| `GroupContainerElem` | 39 | 14 | 4% |
| `ListParamElem` | 39 | 14 | 4% |
| `TableElem` | 32 | 24 | 3% |
| `ExplodedElem` | 22 | 11 | 2% |
| `TabElem` | 10 | 10 | 1% |
| `CalendarElem` | 10 | 10 | 1% |
| `ExplodedFormElem` | 8 | 7 | 1% |
| `RectangleShapeElem` | 4 | 3 | 0% |
| `EllipseShapeElem` | 3 | 1 | 0% |
| `LineShapeElem` | 2 | 2 | 0% |
| `PivotElem` | 1 | 1 | 0% |
| `CustomizedElem` | 1 | 1 | 0% |
| `RangeElem` | 1 | 1 | 0% |

- **Commit 275/79 页**是主力：工厂没有工具栏，动作全靠按钮；**Empty 77/50 页**是弹窗底部弹性占位（把按钮顶右）。
- 表族合计 115 个（Table 32 + FormTable 53 + Exploded 22 + ExplodedForm 8，覆盖 38+24+11+7 页）→ **表格打底、图表点缀**；稀有类（Pivot/Customized/Range/Ellipse 各 1）样本不足，不当规律。

## 2. 通用字段骨架

**每个 model 都 100% 带这 23 个键**（1020/1020，模板必须写齐）：
`__class__ __index__ name pos size visible enabled depth fmts mobileV floating exportDataSheet exportBG allowFullScreen layoutLock descPosType padding`

| 键 | 实测 | 说明 |
|---|---|---|
| `name` | 中文流水号 | 页内唯一；**与查询参数同名会被当参数控件引用**（工厂 115/141 这么做） |
| `pos` / `size` | `{"x":int,"y":int}` / `{"width":int,"height":int}` | **是 dict 不是数组** |
| `visible`/`enabled` | true 1020/1020 | 隐藏靠 `interactions` 条件，不靠 visible=false |
| `depth` `fmts` `floating` `padding` | 0 / {} / 0 / [0,0,0,0] | 叠放、格式、浮动、内边距 |
| `exportDataSheet` `exportBG` `layoutLock` | false | 导出、背景导出、布局锁（**`layoutLock` 不是冻结列**） |
| `allowFullScreen` | true/false | 图表/表全屏 |

外层 `ElemNode{class, model}`，页面 `elems` 是 `{name: ElemNode}` dict。

### 2.1 各类特有键（→ 后为可选键:出现次数）

| 类（数量） | 必有键 / 高频可选键 |
|---|---|
| `CommitModel` 275 | `qinfos, commitModel, dtype(=2), active(=true), def, isCommit, data, filterMap0, commitModels, interval, speed, space, stay, showEffect, isInterval, exc, autoCloseDB, fitHeight` → `script`21、`commit`21、`links`20 |
| `ChartModel` 175 | `qinfos, cinfo, ht, interactive, plotRangeScale, showFullScreenIcon, mobileBrush` → `filter`137、`cache`107、`hls`35、`interactions`12、`layout`10、`links`4、`alertMap`1、`script`1 |
| `TableModel` 32 / `FormTableModel` 53 / `ExplodedModel` 22 / `#116` 8 | 表族公共：`styleId, paged, rowsPerPage, fitWidth, fitHeight, lineNum, colAutoWidth, hrow, spans, qinfos, colFilters, sortType, sortClick, maxDrillSize, pageBarHeight, pageToolbarFormat, displayContentFirst, isDeleteAll, isRetainUnique, left, title, interactive, showFullScreenIcon`；Table 另 `clickSort`5/`rtqinfo`3/`interactions`2/`links`2；FormTable 另 `filter`18/`cache`13/`hls`12/`script`4/`btnCols`1；Exploded 另 `grid`/`alertMap`/`filter`16/`title`9/`hls`7；`#116` 另 `grid, asNewData2Insert` |
| `CardGroupModel` 41 | `subs, size(=205×80), fitSize(=false), showTitle, innerWidth(=189)`、`title`9 |
| `GroupContainerModel` 39 | 只有 `subs` —— 纯容器 |
| `TabModel` 10 | `sidx, subs, alias, showIcon, carousel, carInterval, tabStyle, fit, dir, sizeType, labelWidth/Height/Gap, top/left/right/bottom, inDataPortal`；工厂全部 `dir=0/tabStyle=0/left=0/top=0`（顶部左侧） |
| `FilterListModel` 56 | `fqinfo, attrs, exclude(false), showTitle(true), nblank(false), share(false), titlePType, unselectedTip` → `slist`52、`title`12 |
| `CalendarModel` 10 | `fqinfo, mode, stype(=4), drop(true), dropHeight, showTitle(true), unselectedTip`、`def1/def2`、`sdates1`3 |
| `ComboParamModel` 63 / `ListParamModel` 39 | `pqinfo, selectList, rows(=0), page(=0), totalRows, stype(=0), dropRow(=10), editable(false), mustSel(false), allowNull, ignoreNull(true), isDropAdaptive(true), pselection(false), detailQuery(false), titlePType(=-5)` → `title`47/24、`allLB`36、`filter`22/23 |
| `TextParamModel` 57 | `dtype, nblank, isMultiLine(false), showTitle(true), titlePType(=-5), definedPlaceHolder, dateLevel, fInput` → `val`51、`title`50、`def1`24、`placeholder`20 |
| ↑ 控件类型 | `dtype`/`fInput` 决定：`2`=字符串、`12`=时间戳、`13`=日期选择器（`DateInput type=13` + `def1`）、`14`=时间；见 [../14-文本参数控件类型.md](../14-文本参数控件类型.md) |
| `TextElem`(model=`#100`) 51 | `data`（文本本体，如 `NE-需求产能（单位：万）`）、`commitModel`、`qinfos` |
| 其余 | `EmptyElem` 77 **只有 23 公共键**；`Line`2 `start,end,width,startStyle,endStyle`；`Rect`4/`Ellipse`3 仅公共键+`fmts`；`Range`1(`#106`) `showTick,showCurrent,showMin`；`Pivot`1(`#101`) `clickSortType,expand` |

### 2.2 表族列结构（照抄表格必须看）

`model.qinfos[0].cols[i]` = `#11{col:#8{name,view,dtype,db_type}, sinfo:#63{排序/冻结}}`；
`#8.name` 是**查询输出列名**，`view` 是中文别名（3532 列里 1515 个有 view）。

## 3. 工厂真正用到的可选特性

| 特性 | 字段 | 使用率 |
|---|---|---|
| 行号 | `lineNum` | **6/115 表** |
| 分页 / 宽自适应 | `paged`,`rowsPerPage`,`fitWidth` | 101/115 True（25 行/页 98 个）；94/115 True（21 个并排表关掉） |
| 表头合并 / 表标题 | `hrow`,`spans`,`showTitle`,`title` | hrow 0:108/1:5/2:2；showTitle 91 True/24 False，57 个无 title |
| 点击排序 | `sortClick`/`clickSort` | 1 / 5（`{'报修日期':2}`） |
| 脚本 | `script` | **5/95 页**（见 §4） |
| 联动 | `interactions` | 28 块（点选显示/隐藏） |
| 跳转 | `links` | 52 块 / 28 条真跳转（提交→弹窗页） |
| 数据过滤 | `filter`(#23) | 1534 个 / 57 页 |
| 缓存 / 高亮 | `cache` / `hls` | 107 图 / 35 图、12~13 表 |
| **冻结列** | —— | **0/95**：全文只命中 `layoutLock/fixedComp/frozenFooter`，且 `keepColumnWidth/frozenFooter/keepScrollbar` 115/115 恒 false |
| **tooltip** | —— | **0/95**，无该字段（图表 `ycols[].tip` 存在但未用） |
| **轮播** | `carousel` | 0/175 图、0/10 页签 |

## 4. 全部 5 处脚本原文

| 页面 | 元素 | 脚本 |
|---|---|---|
| 4 个导入弹窗（`机型分布-新能源`/`人员定额`/`工艺人员明细`/`终验收评审` 的 `-弹窗-导入`） | `表格填报1` | `remove("导入");` |
| `工装管理/刀具管理/异常管理/月度异常TOP` | `图表1` 度量 | `sum(iif(col['产线编码']=='全产线汇总',0,col['数据']))` |

→ 工厂把条件聚合写进 SQL（`iif/case when` 排除「合计行」），不在页面算。我方 `data.sql` 照此。

## 5. 容器与嵌套

- `GroupContainer`（39/14 页）：只有 `subs`，给一组元素套逻辑框；页签页里**每个页签一个 GroupContainer，坐标完全相同**。
- `CardGroup`（41/15 页）：`subs`+`size=205×80`+`showTitle`，用于 KPI 卡/分区外壳（`工艺概览` 右上卡、`电控` 分区）。
- `Tab`（10/10 页）：`subs` 指向各页签元素；`dir=0` 横向、`carousel=false`；页签内元素坐标从统一原点写（如 `14,1000`），**切页签只换 subs 不换画布**。

## 6. 元素类 → 生成器 kind

| 工厂类 | spec `kind` | 备注 |
|---|---|---|
| `TextElem`(#100) | `text` | 只支持 `font_size` |
| `TableElem`/`ExplodedElem` | `table` | `columns[{col,width}]` |
| `FormTableElem`/`ExplodedFormElem` | `table` + 提交按钮 | 生成器无填报语义 |
| `ChartElem` | `chart` | `chart`+`x`+`y[{col,color}]` |
| `FilterListElem`/`CalendarElem`、`Combo/List/TextParam`、`CommitElem` | `filterlist`/`date`、`combo`/`list`/`textparam`、`commit`/`barcommit` | 见 03 |
| `CardGroup`/`GroupContainer`/`Tab` | `tabs` 或摊平坐标 | 生成器无卡片容器，摊平最稳 |
| `EmptyElem` / 形状类 | 不生成 / `text` 背景块近似 | 形状仅 9 个，极少 |
