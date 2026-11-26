# 03 · 筛选与参数控件

口径：`FilterListElem`56、`CalendarElem`10、`ComboParamElem`63、`ListParamElem`39、`TextParamElem`57、`CommitElem`275 + 页面级开关字段。

## 1. 谁在用、用多少

| 控件 | 元素数 | 页数 | 每页个数 | 尺寸 (w×h) | 数据源 |
|---|---|---|---|---|---|
| FilterList 下拉过滤 | 56 | 24 | 1~3（多 3） | 240×34（230~332 × 34~40） | `fqinfo.src=16902` 56/56 |
| Calendar 日期过滤 | 10 | 10 | 1 | 324×34（239~373） | `fqinfo.src=16902` 10/10 |
| ComboParam 下拉参数 | 63 | 22 | 1~5 | 240×34（166~577） | `pqinfo.src=16902` 63/63 |
| ListParam 列表参数 | 39 | 14 | 1~4 | 252×36（240~288） | `pqinfo.src=16902` 39/39 |
| TextParam 文本/日期参数 | 57 | 25 | 1~4 | 240×34（116~935） | 无 src |
| Commit 按钮 | 275 | 79 | 1~8 | 102×36（80~235 × 31~47） | 无 |

有过滤控件 29 页、参数控件 40 页、**两者都有 12 页**，有任意控件 **57 页（60%）**；其中 **35 页「顶部筛选条」**（控件 y≤120）、**21 页「左侧/纵向面板」**（ymax>300 且 xmax<400）、1 页例外（`发动机` 把参数放图表标题行）。

## 2. 页面级开关：工厂一次都没用

| 键 | 实测 | 含义 |
|---|---|---|
| `filterArea` | **95/95 = 1** | 固定值（生成器也写 1） |
| `hasFilterArea` | **95/95 False** | 从不启用顶部过滤区 |
| `commitType` | **95/95 = -1** | 页面级不绑提交按钮 |
| `filterAreaElems` | **95/95 空** | 过滤区元素列表恒空 |

→ **筛选/参数/按钮都是普通画布元素**，靠坐标排成「条」或「面板」。生成器 `filter_bar:true` 写同样三个值，但元素仍自带 pos，与工厂一致。

## 3. FilterListElem（56 个，attrs 100% 相同）

```jsonc
{"name":"下拉列表过滤1","pos":[17,334],"size":[240,34],
 "model":{"fqinfo":{"src":<assetref 16902 + path>,"colSortType":0,"srcType":0,"value":<#11 列>},
  "attrs":{"drop":true,"single":false,"dropRow":10,"cols":1,"stype":0,"submit":true,"showBtn":false,
           "isDropAdaptive":true,"sTop":true,"defValAttrs":{"defalutSel":false},
           "ignoreNull":true,"fixedComp":true,"isSelectAll":true,"isShowSelectAll":true},
  "exclude":false,"showTitle":true,"nblank":false,"share":false,"titlePType":-5,
  "unselectedTip":"__Please Select__","slist":<#93 候选值>,"title":"产线"}}
```

**`attrs` 56/56 完全一致**（整块照抄，`defalutSel` 就是这么拼）；`title` 仅 12 个有值（`产线`3、`车间`2，余各 1），44 个靠左侧文本书签；`slist` 候选值 52/56 有（查询列 distinct），空则下拉无选项。

## 4. CalendarElem（10 个）

```jsonc
{"name":"日期","pos":[17,19],"size":[324,34],
 "model":{"fqinfo":{…同 FilterList…},"mode":2,"stype":4,"drop":true,"dropHeight":0,
  "showTitle":true,"title":"日期","titlePType":-5,"unselectedTip":"__Please Select__",
  "def1":{"__class__":"DateValue","lvl":5,"plvl":4,"pre":0,"val":7}}}
```
`mode` 2→5 个、3→4 个、1→1 个（**数字语义样本不足**，按天/周/月理解）；`stype` 全 4；`drop` 全 true；`def1` 4 个 `{lvl:5,plvl:4,val:7}`、2 个 `{lvl:5,plvl:3,val:1}`、4 个 None；`title` 日期5/时间1/None4。

## 5. 参数控件

**ComboParam（63 / 22 页）**
```jsonc
{"name":"车间","pos":[211,19],"size":[240,34],
 "model":{"pqinfo":{"src":<16902>,"colSortType":0,"srcType":0,"value":<#11 列>},
  "selectList":<#93 vals:[#92{val,type:1}],dtype:0,lbdtype:0>,
  "rows":0,"page":0,"stype":0,"dropRow":10,"editable":false,"mustSel":false,
  "detailQuery":false,"pselection":false,"allowNull":false,"ignoreNull":true,
  "isDropAdaptive":true,"titlePType":-5,"allLB":"全部","title":"车间"}}
```
`allowNull` False 34 / True 29（决定默认空或默认第一项）；`rows/page/stype/dropRow` 63/63 全 0/0/0/10；`allLB`：`''`31、None27、`全部`5；`title` 47 个有（`车间`9、`日期`8、`产线`7、`年份`4）。

**ListParam（39 / 14 页）**：与 Combo 同构，但带 `attrs`（**与 FilterList 同一份 ListAttrs**），无 `ignoreNull/isDropAdaptive`。
→ **ListParam = 已提交型参数**（选完要按查询），ComboParam = 即时下拉。`title` 24 个：`车间`6、`产线`4、`机型`3、`模具大类`3。

**补充：11.0 资源导出里的多选列表参数（不计入上面的 95 模板统计）**

- 共享数据集样本：`下拉列表参数_控件与下拉参数_控件的区别 (1).jar`（SHA-256 `058D1CF438EDDB89975253F1AB9FA2D28828381C4ECF6788C750DCB13196CF29`）。
  - 单选 `ComboParamModel`、多选 `ListParamModel` 和被过滤 `PivotElem` 的 `src` 都是同一个 Query-16897（`当月FTT`）。
  - 图表 `filter`：单选 `op=1, b='?{年份_下拉参数_控件}'`；多选 `op=9, b=['?{年份_下拉列表参数_控件}']`；页面 `params=[]`。
  - 即：**控件名就是过滤参数名**，候选来自共享查询，页面层 filter 负责过滤；不需要为筛选建字典查询。
- 查询层样本：`报告页面/工厂已有页面导出/资源导出/工艺管理中心.jar`，页面 `工装管理/模具管理/寿命管理`。
  - `ListParamModel`（`workshop_name`/`model_code`）带 `attrs{single:false, isShowSelectAll:true, isSelectAll:false}`；查询 ParamInfo `multi=true`，SQL 用 `<model_code> and t.model_code IN ?{model_code} </model_code>`。
  - 这是把条件下推到 SQL 的备选写法；当控件与图/表共享数据集时，优先用上面的页面 filter 方式。
- `ComboParamModel` 是单选，不能承担多选/全选。

**TextParam（57 / 25 页）**

| 字段 | 分布 | 说明 |
|---|---|---|
| `dtype` | 13:29、2:7、5:7、10:6、11:6、4:2 | 13=日期、2=字符串、5/10=数值、11=整数 |
| `dateLevel` / `fInput` | day:46/month:10/year:1；Date:29/Double:7/Integer:6/Long:6/Float:2 | 与 dtype 配套 |
| `showTitle`/`isMultiLine`/`definedPlaceHolder` | 50/7；False:53/True:4；False:37/True:20 | 20 个用 `placeholder`：`请输入...`13、`最小值`4、`最大值`2 |
| `def1`/`val`/`titlePType`/`title` | None:33/DateValue:24；40:6、5:6、None:6、`2026-08-01`×3、0.8；-5:53、-7:4；50 个有 title | `日期`8、`开始日期`、`目标值` |

**控件类型由 `dtype` + `fInput.type` 决定（11.0.6b 实测）**：`2`=字符串（`TextInput`，无 `fInput.type`）、`12`=时间戳（`DateInput type=12`）、`13`=日期（`DateInput type=13`，带 `def1`）、`14`=时间（`DateInput type=14`）。工厂日期参数（如 `送检日期开始日`、`工位历史_最小时间`）都是 `dtype=13`，且元素名直接写进 `?{…}`，页面 `params` 不建同名 ParamInfo。详见 [../14-文本参数控件类型.md](../14-文本参数控件类型.md)。

日期参数绑定的查询输出列必须是 `date`/`timestamp` 类型：`cast(substr(measure_time,1,10) as date) as 检测日期`、`cast(substr(measure_time,1,16) as datetime) as 检测时间`，`columns` 写 `type:"date"/"timestamp"`；不要用 `substr` 直接输出字符串。日期 filter 的 `Condition` 用 `type=13/dtype=13/db_type=91`（时间戳才是 `12/12/93`）。

## 6. `?{NAME}`：参数与过滤的真正连接

- 全库 **841 处 / 127 个名字 / 73 页**；位置：`filter.b` 663、`defValue` 91、`data` 53、`c` 32、`title` 1、`rank` 1。
- 高频：`车间`92、`产线`55、`_USER_`42、`选择产线`36、`_NOW_`35、`日期参数1`27、`日期`25、`开始日期`22、`结束日期`22、`工位`20、`当前年份`19。
- **参数元素 141 个，115 个（82%）被同名 `?{名}` 引用** → 硬约定：**控件 name = 占位符名**。
- `defValue` 91 处全是 `?{_NOW_}` / `?{_USER_}` 系统宏。

配套过滤节点统计（1534 个 / 57 页）：op1 单值 950、op5 206、op3 198、op9 89（**数组** `["?{产线}"]`）、op12 20、op0 6（**只有 a、无 b**，a 指向 `#52` 参数列）、op17 6（`negated`）、其余零星。
`a` 类：`#8` 列 897、`FormMeasureCol` 312、`FormDimCol` 135、`#10` 表达式列 58、`ChartMeasureCol` 55、`#52` 28。菜单语义、节点类型和版本对照见[图表过滤运算符](../10-控件对照实验.md#图表过滤运算符)。

## 7. 两种落位形态

**顶部筛选条（35 页）— `产能明细` 1920×784**
```text
类型(Combo) 17,17 240×34 | 提交1 276,17 103×34
表1 17,69 920×248 | 表2 962,69 818×248
下拉过滤1/2/3 17/276/535,334 | 提交2 796,334 103×34
表3 17,384 1770×382
```
规律：`x = 17 + 259×n`（240 + 19），按钮紧跟末控件 +19；**一页可有多条筛选行**（y=17 与 y=334）。

**左侧面板（21 页）— `机加产线信息统一表` 1920×812**
```text
下拉过滤1..5 x≈17~20, y=19/58/97/136/175（步长 39）
表 17,214 1886×580
```
纵向步长 39，无「查询」按钮（过滤自带 `submit:true`）。

**例外**：`产能规划/…/发动机` 两个 TextParam 在图表标题行右侧（`1411,1086` / `1414,1649`，231×36），提交按钮 x≈1660。

## 8. 过滤控件 vs 参数控件

| | 过滤（FilterList/Calendar） | 参数（Combo/List/TextParam） |
|---|---|---|
| `attrs.submit` 有（56/56 true） | 无（List/Combo 用另一套 ListAttrs） |
| 取值进 `filter.b` 的 `?{名}` | 同名 `?{名}`，也可进 `defValue`/`data`/`title` |
| 29 页；页面顶部/左侧紧邻查询按钮；命名 `下拉列表过滤1`/`日期过滤1` | 40 页；图表标题行/表单行内/录入字段旁；命名 `车间`/`产线`/`折扣百分比_NE` |

## 9. 按钮（275 / 79 页）

资源部署包中按钮的链接可能存于 `links.links` 的复杂键 map，其目标页面可用字符串 `url` 表示。下表保留 95 页模板的统计口径。动作编号、多个动作和目标组件绑定见[导出、导入与填报按钮](../12-动态系列与报表动作.md#导出导入与填报按钮)。

| commitType | 个数 | 语义 | 文案 |
|---|---|---|---|
| 2 | 85 | 查询/刷新 | `查 询`25、`搜 索`20、`提 交`20、`查询`7、`刷新`5 |
| 0 | 61 | **纯文本标签**（非按钮） | `产线：?{选择产线}`4、`P计划数据导入`3、`工位：?{工位}`3 |
| 4 | 54 | 行内动作 | `删除`24、`Excel 导入`13、`提交`10 |
| 5 | 36 | 导出 | `导 出`21、`导出`11 |
| 1 | 32 | 表单提交 | `提 交`23 |
| 3 | 19 | 添加行 | `添加行`13 |
| 6/7/8 / None | 15/1/1 / 22 | 导入/编辑/刷新 / 自定义 | `导入`、`主按钮`、`危险按钮` |

275 个全部 `dtype=2`、`active=true`、带 `commitModel`。尺寸 102×36（标准）、100×36（查询/导出）、80×31（行内删除）。
`commitType=0` 那 61 个说明「文本以前用 Commit 做」，新页面请用 `TextElem`。

## 10. 生成器 spec 写法

```jsonc
"filter_bar": true,
"elements":[
  {"kind":"barfilter","filter":"filterlist","name":"下拉列表过滤1","title":"产线","col":"产线","pos":[17,6],"size":[240,34]},
  {"kind":"barcommit","name":"提交1","label":"查 询","pos":[276,6],"size":[100,36]},
  {"kind":"combo","name":"车间","param":"车间","col":"车间","title":"车间","pos":[17,60],"size":[240,34]},
  {"kind":"table","name":"图表1","pos":[17,105],"size":[1894,309],"columns":[…]}
]
```
`col` 必须是**查询输出列名**；`filterlist` 的 attrs 生成器已内置，与工厂 56/56 常量一致，不用改。

**用户 2026-11-26 标准**：筛选控件默认 240×36；查询/提交按钮默认 100×36，自动贴最后一个筛选控件右侧（放不下时移到其下方）；表/图使用组件自带标题；表格文字（`fmts.dFormatArray[].alignAndWrap=5`）和标题居中；表格默认分页；图例不显示标题；`tabs` 默认 `dir=0/tabStyle=0/left=0/top=0`（顶部左侧）。
