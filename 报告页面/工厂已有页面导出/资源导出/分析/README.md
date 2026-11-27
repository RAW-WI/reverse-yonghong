# `资源导出/工艺管理中心.jar` 分析产物

- 源文件：`../工艺管理中心.jar`（2,263,369 B，342 个 zip 条目）
- 导出方式：工厂管理系统 → 资源部署 → **资源导出**
- 工厂版本：vividime **11.0.6b**
- 导出时间：2026-11-23 10:35
- 对照资料：`../../工艺管理中心/`（报告树 → 导出为模板，96 页尝试 / 92 个 jar / 4 页失败）
- 分析日期：2026-11-23

## 一句话结论

资源导出是**资源部署整包**，比「导出为模板」多出查询定义、SQL、连接、参数和依赖闭包；它覆盖了模板导出的全部 96 页（含 4 个导出失败的页面），还多出 22 个同目录页面和 1 个外部依赖页。**唯一少的是每页的预览图 `template_path/*.png`。**

## 先读

- [`分析报告.md`](分析报告.md) —— 对比证据、数字、限制和使用建议
- [`NOTES.md`](NOTES.md) —— 本次分析的决策记录与待办
- [`bundle.json`](bundle.json) —— 全部查询/页面/连接/表的结构化目录（约 1.4 MB）
- [`sql/`](sql/) —— 89 条可读 SQL（Oracle 38 / MySQL 51），原样保留参数占位符
- [`connections.json`](connections.json) —— 6 个连接（密码已脱敏）
- `tables.csv` —— 表 → 查询 → 页面
- [`query-pages.json`](query-pages.json) —— 查询 → 页面
- [`manifest.json`](manifest.json) —— 341 个资产的依赖清单
- `queries.csv` / `pages.csv` —— 扁平索引

CSV 为当次分析生成的本地索引，Git 中提供 `bundle.json`、`query-pages.json` 和 `manifest.json`。

## 关键数字

| 项 | 资源导出 | 导出为模板 |
|---|---:|---:|
| 页面定义 | **119**（118 + 1 大屏） | 92 个 jar（96 页尝试） |
| 查询资产 | **207**（188 + 5 组合 + 5 流程 + 9 REST） | 0（只有 `.eqry` 结果快照） |
| SQL | **89 条** / 195,372 字符 | 无 |
| 连接 | **6**（2 JDBC + 4 REST） | 无 |
| 主题 / 表格样式 | 1 / 8 | 有 |
| 数据快照 `.eqry` | 56 页 / 145 个 / 517 KB（解压后） | 有 |
| 预览图 PNG | **无** | 每页 1 张 |
| 体积 | 2.26 MB | 14.76 MB |

## 相关产物

- 单页克隆示例（资源导出 → live 模板 jar）：[`../工艺节拍/yonghong/README.md`](../工艺节拍/yonghong/README.md)
- 工具：`vdbi_tool/vdbi/repack.py`，命令 `python3 -m vdbi.cli clone <资源导出.jar> -o <页面.jar>`

## 安全说明

- 两个 JDBC 连接的 `pass` / `encryID` 是 `DefPHashPWDVerifier` 加密值，**未解密**；本目录的 `connections.json` 只保留主机/端口/用户/驱动。
- 9 个 REST 查询共用的 `apim-appcode-key` **未写入任何产物**（原文只在 jar 内）。
- SQL 中可能包含业务口径、人员/产线名称；本目录仅用于本仓库的逆向与重建，请勿外发。
