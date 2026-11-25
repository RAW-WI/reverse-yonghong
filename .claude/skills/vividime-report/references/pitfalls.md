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

16. ★ **查询预览或页面打开时弹「参数」对话框**：检查查询 `params`、SQL 占位符及元素 `filters.param`。简单筛选按[无 SQL 参数配方](recipes.md#0-110-无-sql-参数的过滤)迁移，并删掉已弃用的参数声明和控件。业务仍需要参数时，为其提供取值和预览默认值。
17. ★ **`InvalidDependenceException: … 与参数组件 … 同名的参数`**：参数控件元素名与查询参数名重名。修法：元素名换掉（如 `产线参数` vs 参数 `LINE`）。
18. ★ **`dtype=12` 的日期参数改值后不重查**：12 会绑成 JDBC `?`，SQL 文本不变 → 命中结果缓存。修法：用 `dtype=2`（字符串）让值内联；日期控件选值不回写是本机产品的已知缺陷，交互式时间筛选暂不可靠。
19. **参数默认值为空 / 显示「空」**：`defValAttrs.defalutSel` 默认 false，且 `allowNull` 会先给一个空选项。修法：`default_first: true`（生成器会同时置 `allowNull=false`），或显式 `values`。

## 图表

20. ★ **多条线同色**：每个 `y` 都没写 `color`。修法：逐条写 `color`（生成器已支持 `_paint(y, mtype, color)`）。
21. **x 轴标签被截断成 `26-…`**：分类 >12 且标签 >4 字符。修法：短标签（`%y%m`、`%H:%i`）。
22. **悬停提示出现别的页面列名**（如 `产品种类/利润_总和`）：克隆的 `LineMarkOpt` 自带 `tipFmt`；生成器已用 `_tip_format(spec)` 重写，spec 里给 `tip` 可再覆盖。
23. **图例不渲染**：`cinfo.legends.visible` + `LegendOpt.visible` 都无效（10.2 已知）。修法：把图例写进标题。
24. **饼图渲染成「列表 + 圆点」**：本机 10.2.5 没有可参考的已绑定饼图样例，饼图未打通；优先用折线/柱状。

## 环境 / 工具

25. **桌面端不接受 `--remote-debugging-port`**（`bad option`）：CDP 接不了桌面端；验证用「浏览器打开 viewer URL + 截图」。
26. **杀掉 vividimeDesktop 会停 Jetty**：BI 服务由桌面端托管。
27. **`G.parse_data` 解请求体越界**：请求体尾部有 `id/isH5/_fireTS_` 等字段。修法：`G.Reader` + `parse_entries(r, 2)`。
28. **`G.set_` 改完不生效**：`set_` 只对传入节点生效；改 `model` 后必须 `G.set_(node,"model",model)` 写回（历史上 `exc` 没删掉就是这个原因）。

## 交付 / 环境（工厂内网）

29. ★ **对工厂平台自动 import 会真的建资源**：内网不允许随意新增模板。修法：本地只 build+verify，jar 交用户手动导入（见 [handoff.md](handoff.md)）。
30. **连接/assetId 跨环境失效**：`data.connection`、`connectionId`、查询 `assetId` 都是环境相关的；本机示例值到工厂一定解析不到。修法：交付说明写「导入后绑定贵方数据源」，或先拿用户提供的连接信息再 build。
31. **无头浏览器在平台上点操作**：可能误建/误改生产资源。修法：只读（截图、读 DOM）；需要 SQL 证据时请用户导出日志。

