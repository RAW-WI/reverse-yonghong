---
name: vividime-report
description: Build importable vividime (永洪 BI) report pages (dashboard jars) from data and JSON specs, including tables, charts, filters, parameters and live MySQL queries. Use when the user asks to 画/生成 vividime 报表页面、做 jar、做筛选/参数/图表/交叉表、把数据接到页面上，or mentions vdbi_tool, 报表页面, 永洪, 筛选条, 参数化查询, 电压/型砂/产能 报表.
---

# vividime 报表生成（数据 → 页面 jar）

把「建表/取数 → 写 spec → 生成 jar → 导入 BI → 验证截图」串成一条可复现流水线。
生成器在本仓库 `vdbi_tool/`，**不要手写二进制**；页面 = JSON spec + `python3 -m vdbi.cli build`。

## 环境（只读一次，必要时核对）

| 项 | 值 |
|---|---|
| BI 服务 | `http://127.0.0.1:8090/bi/`（由桌面端 vividimeDesktop 托管的 Jetty） |
| bihome | `/Applications/vividimeBI/vividime/bihome` |
| MySQL | `docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime` |
| 页面 URL | `http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db` |

## Quick start（4 条命令）

```bash
# 0) 建表 + 数据（中文一定要 utf8mb4）
docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime < examples/电压趋势5min-建表.sql

# 1) 写 spec（从 examples/ 抄最近的同类页面，改 SQL/列/元素）
#    索引：examples/README.md（按「明细表/图表/筛选/参数/页签」分类，标了 ✅/⚠️）
#    examples/电压趋势5min.json   → 折线 + 超限分色 + 默认今天
#    examples/型砂分析-筛选.json   → 明细表 + 筛选条
#    examples/型砂分析.json        → 参数化查询(?{NAME} 可选块)

# 2) 生成 + 验证
cd vdbi_tool
python3 -m vdbi.cli build ../examples/电压趋势5min.json -o ../examples/out/电压趋势5min.jar
python3 -m vdbi.cli verify ../examples/out/电压趋势5min.jar      # 期望 "ok": true, "problems": []

# 3) 导入（build 一次就必须 import 一次，否则 assetId 对不上）
python3 -m vdbi.cli import ../examples/out/电压趋势5min.jar --overwrite
```

然后用浏览器/Playwright 打开页面 URL 截图，并看 `mysql-general.log` 确认 SQL 真的执行了。

## 三个工作流

### A. 明细表 + 筛选条（用户点筛选 → SQL 出现 WHERE）
1. spec 顶层加 `"filter_bar": true`。
2. 元素：`text` 标题 + `barfilter/barfilter`（`kind:"barfilter", filter:"filterlist", col:"查询输出列名"`）+ `barfilter/filterlist` 的日期过滤（`filter:"date"`）+ `table` + `commit{name:"查询", label:"查 询"}`。
3. 生成器会自动写页面标量：`hasFilterArea=false / filterArea=1 / filterAreaSize=0 / commitType=-1`。

### B. 参数化查询（页面打开/提交时用 `?{NAME}`）
1. `data.params: [{"name":"STIME","dtype":2}, …]`，SQL 里写 `<STIME> and ts >= ?{STIME} </STIME>`（空值整块消失）。
2. 参数控件元素 `kind:"combo"|"list"|"textparam"`，元素名 **不能**与参数名同名；`param` 指向参数名。
3. 默认值：`default_first: true`（取候选第一个）或 `values: [...]`。

### C. 图表（折线/多系列/超限标红/柱/饼）
1. `kind:"chart", chart:"line"`，`x:["时间"]`，多个 `y:[{col,color}]`（**每条线必须给 color**）。
2. 多系列 = SQL 透视成多列度量（`series` 传分组列名会崩）。
3. 超限标红：每条线拆「正常段/超限段」两个度量，超限段统一红色（见 references/recipes.md §5）。
4. 同一张图里不要放 288 点的高密度 bar/point 标记（会铺满或看不见）。

## 十条硬规则（违反必翻车）

1. **一次 build 一次 import**：`build_jar` 每次生成新的 query uuid，只 build 不 import 会得到空表。
2. **改 SQL 必须换 `data.name`**：服务端不覆盖同名查询资产，否则仍跑旧 SQL（报 `Unknown column …` 或旧数据）。
3. **元素名不能与查询参数同名**（`InvalidDependenceException`）；同页元素名唯一。
4. **SQL 必须带中文别名**，不要 `select *`（会被重建成 `SELECT 序号 AS LONG_COL_0` → `Unknown column`）。
5. **过滤器 `col` 写查询输出列名**（服务端把查询包成 `SUB_QRY`，写基表列会 `Unknown column`）。
6. **`?{NAME}` 参数 `dtype` 用 2（字符串）**；`dtype=12` 会被绑成 JDBC `?`，SQL 文本不变 → 命中结果缓存不重查。
7. **中文数据入库/查询必须 `--default-character-set=utf8mb4`**，否则 `1#母线` 匹配不上、透视列全 NULL。
8. **表格要能滚出全部行**：`pageScrollType=0` + `fitWidth=false` + `paged=false`；服务端导入会丢掉零值字段（首屏可能空，点一次「查询」即出数）。
9. **`commitType=2` 才是「提交」**；`9` 是「清空过滤」。
10. **时间/日期类过滤在 10.2 有缺陷**：Calendar 过滤器提交后退化成 `DefGQuery` 空网格且不发 SQL；日期参数控件选值不回写。默认今天请写进 SQL（`date(ts)=curdate()`）。

## 验证（每页必做）

```bash
cd vdbi_tool && python3 -m vdbi.cli verify <jar>            # 结构自检
docker exec local-mysql84 sh -c "tail -n 200 /tmp/mysql-general.log" | grep -i "select" | tail -3
```

- 打开页面后必须能看到数据（或明确知道是「首屏空、点查询后出数」）。
- 筛选/参数动作后，general log 里要出现对应 `WHERE …`（否则只是控件变了）。
- 截图存档到 `docs/img/` 或 `examples/out/`。

## 参考（按需加载，不要一次全读）

- [references/spec.md](references/spec.md) —— spec 全字段与元素类型速查
- [references/recipes.md](references/recipes.md) —— 4 个可直接复制的页面配方
- [references/pitfalls.md](references/pitfalls.md) —— 20 条坑：现象 → 根因 → 修法
- [references/verification.md](references/verification.md) —— 验证与排错手册（日志、错误码、反编译）
- [scripts/scaffold_spec.py](scripts/scaffold_spec.py) —— 生成最小 spec 骨架
- [examples/README.md](../../../examples/README.md) —— 现有 11 份 spec 的分类索引（按「我要做…」挑样例）
- 深度背景：仓库 `docs/报表开发手册.md`、`docs/筛选组件实现.md`、`docs/逆向报告.md`
