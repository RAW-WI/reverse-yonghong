# 提取的 SQL（89 条）

- 来源：`../../工艺管理中心.jar` 中 `Query-16897` 资产的 `sql` 字段。
- 文件名：`NNN__<资产路径>.sql`，`NNN` 只是提取序号，便于排序；完整路径见文件头 `-- asset:`。
- 每个文件头四行：`asset` / `connection` / `assetId` / `params` / `tables`。
- SQL **原样保留**，包括：
  - 永洪参数块 `<参数名> ... ?{参数名} </参数名>`；
  - `--` / `/* */` 口径注释；
  - CTE、大小写、换行。
- `connection` 行标明 Oracle / MySQL；对应连接配置见 [`../connections.json`](../connections.json)。
- 89 条 = 188 个基础查询中的 89 个非空 `sql`；其余 99 个是直连表查询（无 SQL，字段见 [`../bundle.json`](../bundle.json) 的 `selectedInfo` + `bcols`）。

使用前请把 `<参数>` / `?{参数}` 替换成实际参数或目标平台的参数语法；不要直接在生产库全量执行长 SQL。
