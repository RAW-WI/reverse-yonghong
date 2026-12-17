# 坑位清单（现象 → 根因 → 修法）

按「遇到什么现象」查，不要从头读。带 ★ 的是最常踩的。

## 生成 / 导入

1. ★ **导入后表格空、但点一次查询就有数**：10.2 带筛选控件的页面实测可在首屏进入 `DefGQuery`（空网格）。仅需固定筛选时用图表或表格的 `filters.value`。需要交互时按目标版本检查首次加载与提交行为。
2. ★ **build 之后页面空表 / `资源 … 不存在`**：`build_jar` 每次生成新的 query uuid，没 import 就打开 → assetId 未注册。修法：build 一次立刻 import 一次。
3. ★ **改了 SQL 但页面还是旧数据 / `Unknown column 'xxx' in field list`**：服务端**不覆盖同名查询资产**。修法：每次改 SQL 都换 `data.name`。
4. **导入报 `class g5.common.rep.AssetRef cannot be cast to class g5.meta.QInfo`**：把表格 `rtqinfo` 整体换成了裸 AssetRef。修法：保持 QInfo 形状，只改 `rtqinfo.src`。
5. **导入成功但页面结构变了**（`pageScrollType`/`fitWidth`/`lineNum`/`showTitle` 这些 false/0 字段消失、`elems` 顺序变哈希序、`qryRoot` 多 `Dashboard` 节点）：服务端用 STORE hints 重写，零值被省略。修法：不要指望这些零值在导入后保留；需要它们时改为「直写页面」验证或换等价写法。
6. **`import --overwrite` 后资产树出现一堆同名页面**：每次 build 新 page_id，导入只新增目录。修法：调参时手工删 `<bihome>/dashboard/__template__/<page_id>/`。

## SQL / 数据

7. ★ **中文匹配不上、透视列全 NULL**：MySQL 客户端没带 `--default-character-set=utf8mb4`（双重编码）。修法：所有 `docker exec … mysql` 都加这个参数。
8. ★ **`Unknown column '序号' in 'field list'`**：SQL 写了 `select *`，服务端按 bcols 重建成 `SELECT 序号 AS LONG_COL_0`。修法：显式列 + 中文别名。
9. **`Expression #2 of SELECT list is not in GROUP BY … only_full_group_by`**：聚合查询里混了未聚合列（或 `date_format(ts)` 与 `ts` 不一致）。修法：GROUP BY 与 SELECT 的表达式逐字一致。
10. **改了库里的数据，重载页面截图一模一样、general log 也没有新 SQL**：live 查询有结果缓存。修法：看「首次打开」的 general log，或做一次会改查询的动作（改筛选/参数、点提交）再抓日志。

## 筛选（filter_bar）

11. ★ **点筛选后 SQL 没有 WHERE**：`TableModel.exc=true`（`QDBModel.exclude()`）会让 `getQueryDep` 跳过依赖边，筛选永远不刷新表格。生成器已修（`make_table` 不写 exc），自定义脚本里也别写。
12. ★ **筛选器的 `col` 写基表列名**：服务端把查询包成 `SUB_QRY`，只有**查询输出列名**可用；否则 `Unknown column 'production_line'`。修法：`col` 写中文别名。
13. **筛选器加了但不渲染 / 只有标题**：元素 `depth` 重复。生成器按顺序分配唯一 depth，手写 spec 时别固定 depth。
14. **`commitType=9` 变成「清空过滤」**：9 是清空，2 才是提交。生成器 `barcommit` 固定写 2。
15. **筛选页首屏空、点查询才出数**：见坑 1，属产品行为。

## 参数

16. ★ **查询预览或页面打开时弹「参数」对话框**：查询声明了 `?{NAME}` 但页面没有对应参数控件。修法：加参数控件（`combo`/`list`/`textparam`），或删掉 `params` 让 SQL 不带参数；简单筛选优先按[无 SQL 参数配方](recipes.md#0-110-无-sql-参数的过滤)迁移，并删掉已弃用的参数声明和控件。
17. ★ **`InvalidDependenceException: … 与参数组件 … 同名的参数`**：10.2 页面 ParamInfo 模式下参数控件元素名与查询参数名重名。修法：元素名换掉（如 `产线参数` vs 参数 `LINE`）。11.0 直接用控件名引用 `?{控件名}` 时允许同名（日期控件 `STIME`、工厂 `送检日期开始日`），不要再建同名页面 ParamInfo。
18. ★ **`dtype=12` 的日期参数改值后不重查**：12 会绑成 JDBC `?`，SQL 文本不变 → 命中结果缓存。修法：用 `dtype=2`（字符串）让值内联；10.2 日期控件「选值不回写页面参数」是已知缺陷，交互式时间筛选暂不可靠。
18a. ★ **11.0 日期选择器要用 `TextParamModel dtype=13` + `fInput DateInput type=13`**，不是 `CalendarElem`，也不是 `finput:0` 文本框。工厂做法：元素 `name` 直接写 `?{…}` 占位符（如 `STIME`/`送检日期开始日`）、`page_param:false`、不建同名页面 ParamInfo；图表 filter `type=13/dtype=13/db_type=91`。样本与证据见 `kb/14-文本参数控件类型.md`。日期过滤列必须是 `date` 类型（SQL `cast(... as date)`），时间列用 `timestamp`（`cast(... as datetime)`）；不要 `substr` 出字符串再套日期控件。
19. **参数默认值为空 / 显示「空」**：`defValAttrs.defalutSel` 默认 false，且 `allowNull` 会先给一个空选项。修法：`default_first: true`（生成器会同时置 `allowNull=false`），或显式 `values`。
19a. ★ **用 `(?{NAME}='全部' or 列=?{NAME})` 模拟全选**：把业务值 `'全部'` 塞进参数和字典，SQL 里多一次判断，且用户永远无法只筛真实值。修法：多选用 `kind:"list"`（`ListParamModel`，`multi:true`、`show_select_all:true`），并让筛选控件与被过滤图/表**共享同一查询数据集**：控件 `query`/`pqinfo.src` 指向该数据集，图/表 `filters` 用 `{"col":"工序号","op":"in","param":"控件元素名"}`。控件加 `page_param:false`，不用建字典查询、不写 SQL 参数。需要把条件下推 SQL 时，才用 `<NAME> and 列 in ?{NAME} </NAME>` + 查询 ParamInfo `multi:true`。
19b. ★ **为下拉筛选单独建字典查询**：多一套 Query 资产、页面参数和候选数据，候选与图/表数据可能不一致，还要维护 `?{NAME}`。修法：控件与被过滤图/表共享 `query`，`col` 写输出列，控件 `page_param:false`，图/表 `filters[].param` 写控件元素名；多选 `op:"in"`。19a 的共享数据集写法见 [filter-controls.md](filter-controls.md)。
19c. ★ **级联筛选（机型依赖工序、模具依赖工序+机型）**：给下游控件写 `filters:[{col:"工序号",op:"in",param:"工序下拉"}]`，生成器写到控件 `model.filter`，不要写 `filterMap0`。样本见 `铸造二-尺寸超差TopN.jar` 的 `机型下拉`/`模具下拉`；详见 [filter-controls.md](filter-controls.md) §2.1。
19d. ★ **下拉候选显示空白**：`pqinfo.value/label.col.view` 被清空（旧 donor 清理逻辑）。生成器现在把 `view` 写成控件 `col`；自定义脚本不要只改 `name` 不改 `view`。
19e. ★ **明细表只显示一页/没有表头**：表 `showTitle` 默认关、`paged` 被写死 false。生成器现在：有 `title` 自动 `showTitle=true`，`paged` 默认 true（工厂 84/95、用户优化样板都分页）；需要一屏滚全量时显式 `paged:false`。

## 图表

20. ★ **多条线同色**：每个 `y` 都没写 `color`。修法：逐条写 `color`（生成器已支持 `_paint(y, mtype, color)`）。
21. **x 轴标签被截断成 `26-…`**：分类 >12 且标签 >4 字符。修法：短标签（`%y%m`、`%H:%i`）。
22. **悬停提示出现别的页面列名**（如 `产品种类/利润_总和`）：克隆的 `LineMarkOpt` 自带 `tipFmt`；生成器已用 `_tip_format(spec)` 重写，spec 里给 `tip` 可再覆盖。
23. **图例不渲染**：`cinfo.legends.visible` + `LegendOpt.visible` 都无效（10.2 已知）。修法：把图例写进标题。
24. **饼图渲染成「列表 + 圆点」**：本机 10.2.5 没有可参考的已绑定饼图样例，饼图未打通；优先用折线/柱状。
24a. ★ **打开图表报 `Unknown column 'pass_rate' in 'table list'`**：克隆度量的 `text.cols`（`pass_rate/合格百分比`）和 `topt.keys`（`Count_pass_rate/Sum_pass_rate`）残留 donor 列，服务端把它们拼进 `SUB_QRY` 外层 SQL。生成器 `_clean_measure_display()` 已清空并重绑自身列；**旧 jar 必须用当前工具重新 `build11`**。同时注意 `_mopt_donor` 的缓存对象要 `deepcopy` 后再挂到度量，否则多图会共享同一个 `mopt`，后建的图会覆盖前面的提示语/合计键。
24b. ★ **柱/线颜色不生效或出现两套颜色**：`DefColorGuide` 同时有直接 `color` 和 `cpattern.color/rtcolor` 两个槽；只改一个，UI 保存后可能被另一个覆盖。生成器 `_paint()` 现在两个槽都写同一个颜色。用户优化样板 `铸造二-尺寸超差TopN.jar` 的 TOP 柱用 `#357ABD`。
24c. ★ **图标题不显示 / 悬停运行时标题还是 donor 列名**：`cinfo.xtitle.visible=false`，`rttitle` 残留 `产线/合格百分比_总和`。生成器有 `title` 时现在打开 `visible`，并把 `rttitle` 写成 `x/y` 列名（如 `铸造编号/超差量`）；spec 可用 `rttitle` 覆盖。

## 环境 / 工具

25. **桌面端不接受 `--remote-debugging-port`**（`bad option`）：CDP 接不了桌面端；验证用「浏览器打开 viewer URL + 截图」。
26. **杀掉 vividimeDesktop 会停 Jetty**：BI 服务由桌面端托管。
27. **`G.parse_data` 解请求体越界**：请求体尾部有 `id/isH5/_fireTS_` 等字段。修法：`G.Reader` + `parse_entries(r, 2)`。
28. **`G.set_` 改完不生效**：`set_` 只对传入节点生效；改 `model` 后必须 `G.set_(node,"model",model)` 写回（历史上 `exc` 没删掉就是这个原因）。

## 交付 / 环境（工厂内网）

29. ★ **对工厂平台自动 import 会真的建资源**：内网不允许随意新增模板。修法：本地只 build+verify，jar 交用户手动导入（见 [handoff.md](../../docs/workflows/handoff.md)）。
30. **连接/assetId 跨环境失效**：`data.connection`、`connectionId`、查询 `assetId` 都是环境相关的；本机示例值到工厂一定解析不到。修法：交付说明写「导入后绑定贵方数据源」，或先拿用户提供的连接信息再 build。
30a. **资源包多带一个用不到的连接**：旧 `build11` 无条件打包 `新动力` + `永洪填报`。现在只打包查询实际引用到的连接；全页只查 `新动力` 时导入后不会再出现 `永洪填报`。用户优化样板 `铸造二-尺寸超差TopN.jar` 即只带 `新动力`。
31. **无头浏览器在平台上点操作**：可能误建/误改生产资源。修法：只读（截图、读 DOM）；需要 SQL 证据时请用户导出日志。



## 32. 「日期控件」被生成为文本输入框

**现象**：`kind:"textparam"` 生成出来是一个普通输入框，要手输日期。
**根因**：`textparam` 的 `elem_dtype` 缺省是 12（时间戳），写了 `finput:0` 更是直接变成 dtype=2 的纯文本框。
**修法**：用 `kind:"dateparam"`（或 `textparam` + `elem_dtype:13` + 日期列 `type:"date"`）；`col` 是 date 列时生成器会默认给 13。`finput:0` 与日期选择器互斥，同时写会被生成器报错拦下。

## 33. 默认资源目录撞上已有页面（导入会覆盖）

**现象**：生成页面默认落在 `AI生成` 目录，多次生成/不同人生成同名页会覆盖旧页面。
**修法**：`build11` 在 `resource_folder` 未填时默认用 `外部导入/<本地|工厂>/<指标所属板块>/<指标名称>_<yyyymmdd>`（环境见第 34 条；板块取 spec 的 `board`，指标取 `indicator`，缺省 `未分类`/页面名）。生成时会对照仓库里已有 jar / manifest 路径与自建 ledger（`vdbi_tool/.generated_paths.json`），撞名自动追加 `_2`、`_3`。**同一 spec 重生成同一路径允许**（ledger 里记为自己生成的）。想固定业务目录就显式写 `resource_folder`。

## 34. 执行环境目录必须区分（本地 / 工厂）

**固定规则**（2026-12-17 起）：生成物的资源目录一律为 `外部导入/<环境>/<指标所属板块>/<指标名称>_<yyyymmdd>`，
`<环境>` 只有两个值：

| 执行环境 | 版本 | 目录层 | 另外的标识 |
| --- | --- | --- | --- |
| 本地 vividimeDesktop / 本地服务 | 10.2 | `本地` | 10.2 页面 id 以 `本地_` 开头（bihome 目录 `dashboard/__template__/本地_<名字>_<ts>_32/`） |
| 长安工厂平台 | 11.0 | `工厂` | `resource_folder` = `外部导入/工厂/...`（无 `resource_folder` 时 `build11`/`workspace11` 自动生成） |

- 环境由构建 profile 决定：`build` → 本地（10.2），`build11` → 工厂（11.0）；`rebuild` 自动判 profile。也可以在 spec 里显式写 `"env":"本地"` / `"env":"工厂"`（别名 local/factory/10/11）；与 profile 冲突会抛 `ValueError`。
- 显式写的 `resource_folder` 也必须带环境层：旧写法 `外部导入/<板块>/...` 会自动补上 `<环境>/`；写成另一个环境（例如 11.0 却写 `外部导入/本地/...`）或不在 `外部导入/` 之下会直接报错，不会混放。
- 不要把本地和工厂的产物混在同一目录；本地 10.2 服务导入 11.0 资源包会报「资源不适配」。

## 35. 主题不统一 / 写了 spec.theme 后用 theme.json 改主题无效

**现象**：改了根 `theme.json`，重出的页面主题没变（还带着旧的 themeId）。
**根因**：spec 里显式写了 `"theme": "SYSTEM_CLASSIC_BLUE"`，优先级高于项目主题配置；10.2 旧模板/旧 workspace 骨架自带这行。
**修法**：新 spec 不要写 `theme`，让它继承仓库根 `theme.json`（`local` 10.2 / `factory` 11.0 两节）。
要统一整项目主题，只改 `theme.json`（并保留 `themes/` 下的资产文件）；`python3 -m vdbi.cli theme` 可查生效配置。
10.2 仅改 themeId/uniqueTheme 可能看不到视觉变化（元素显式 fmt 覆盖），不要据此断言主题未生效。
