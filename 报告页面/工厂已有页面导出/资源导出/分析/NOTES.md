# NOTES

## 2026-11-26 多选列表参数补充

- 共享数据集样本：`下拉列表参数_控件与下拉参数_控件的区别 (1).jar`（SHA-256 `058D1CF438EDDB89975253F1AB9FA2D28828381C4ECF6788C750DCB13196CF29`）。单选/多选控件和被过滤图表都指向同一个 Query-16897；图表 filter 用控件名（`?{年份_下拉参数_控件}` / `?{年份_下拉列表参数_控件}`，多选 op=9 数组）；页面 params 为空。**推荐：控件与图/表共享数据集 + 页面 filter，不建字典查询。**
- 查询层样本：页面 `工艺管理中心/工装管理/模具管理/寿命管理` 的 `model_code`/`workshop_name` 是 `ListParamModel` 多选；查询 `模具寿命_缸体` 的 ParamInfo `multi=true`，SQL `<model_code> and t.model_code IN ?{model_code} </model_code>`。这是把条件下推到 SQL 的备选写法。
- `ComboParamModel` 是单选，不能替代多选。详见 `docs/报表开发手册.md` §8.1。

## 2026-11-23 资源导出 jar 分析

- 目标：判断 `资源导出/工艺管理中心.jar` 是否比「导出为模板」更完整，并提取可用的查询层资料。
- 结论：资源导出是「资源部署」整包，341 个资产；含 119 页、207 个查询、89 条 SQL、6 个连接；模板导出只有 92 个页面 jar，缺 SQL/连接。详见 `分析报告.md`。
- 产物：
  - `bundle.json` / `manifest.json` / `connections.json` / `query-pages.json`
  - `queries.csv` / `pages.csv` / `tables.csv`
  - `sql/`（89 个 .sql，原样保留参数占位符和口径注释）
- 决策：
  - JDBC 密码（DefPHash）不解密、不落盘；`connections.json` 只保留主机/端口/用户/驱动。
  - 9 个 RestfulQuery 共用的 `apim-appcode-key` 从所有产物中脱敏，原文只在 jar 内。
  - 不复制原始 jar 内容到本目录；源文件仍在 `../工艺管理中心.jar`。
  - 表名是启发式提取（`FROM/JOIN` + CTE 过滤），19 个查询没有物理表；不做完整 SQL 解析。
- 已知限制：
  - 资源包不是单页模板：dashboard 内查询引用是 `16897`，模板导出会改写为 `16902` 并加 `rtqinfo`；不能直接替换模板 jar 的 dashboard。
  - 资源包没有 `template_path/*.png` 预览图；看页面外观仍需模板 jar。
  - `.eqry` 是导出时点快照，不是实时数据。
- 待办（可选）：
  - 把 `.eqry` 解压成 CSV，做字段级样例；
  - 把 89 条 SQL 与 dataphin 当前表结构做字段级比对；
  - 修 4 个模板导出失败页（`质保期评审管理`、`质保期评审-弹窗`、`项目管理录入`、`机加/产线历史`）后重导模板。
