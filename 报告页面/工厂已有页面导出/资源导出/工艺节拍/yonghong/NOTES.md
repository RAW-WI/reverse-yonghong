# NOTES

## 2026-11-23 资源导出单页 → 完整资源部署包

- 目标：后续页面统一走工厂 11.0 的「资源部署」路径，输出完整部署包。
- 输入：`../../工艺节拍.jar`（19 个 zip 条目：2 dashboard、5 query、1 flow、
  2 connection、theme + 8 styles；单页导出，`selected=true` 1 个）。
- 主产物：`out/工艺节拍-部署.jar`，页面名 `工艺节拍-部署`，18 个资产。
- 做法（`clone --format resource`，单页源 = 完整闭包模式）：
  - 保留源单页 jar 的全部资产（含依赖页 `机加产线信息统一表`、两个连接）；
  - 只把 `selected=true` 的 dashboard 改名为新页面路径/id；
  - 同步改写 metaInfo 的 selected dashboard ref、所有 deps 中的旧页面引用；
  - 改写所有 dashboard/query 资产里的 16640 页面引用（参数 owner 等）；
  - theme/styles/查询/连接保持源路径/id；
  - 输出 `metaInfo(ptype=z, over=False)` + `Dashboard-*` + `Query-*` + `Theme-*` + `TableStyle-*`，
    无 `template_path` 缩略图。
- 校验：
  - `vdbi verify`：`ok=true`、`wire_profile=11.0`、`pages=2`、`live_queries=5`、`problems=[]`；
  - 18 个条目全部 `g5io.parse → serialize` 逐字节往返；
  - 新页面 `params[*].owner` 全部指向新页面；`uniqueTheme.ref` 仍指向 `custom/新动力可视化项目`；
  - **未做导入实测**：本机无 vividime（127.0.0.1:8090 不可达）。
- 决策：
  - 单页源 jar 本身就是“页面 + 依赖闭包”，因此默认复制全部资产，保证 `提交4` 链接、
    `永洪填报` 依赖页、两个连接都在包内。
  - 连接默认随包携带（resource 格式）；`--without-connections` 可关闭。
  - 页面名默认 `<源名>-live`；本包显式 `--name 工艺节拍-部署`。
  - 仍保留早期的报告模板 live 版 `out/工艺节拍-live.jar`，作为可选路径。
- 待办：
  - 工厂侧手动「资源部署」导入 `out/工艺节拍-部署.jar`，确认页面出数、筛选/查询、
    `提交4` 跳转和 `永洪填报` 依赖页；
  - 若导入失败，优先核对 metaInfo `infos` 的 selected/deps、连接资产路径/id、
    以及 11.0 dashboard/query 的类索引；
  - 后续新页面（spec 生成）需要决定：原生 11.0 builder，还是 10.2 页面体 + 11.0 部署外壳。
- 工具：
  - `vdbi_tool/vdbi/repack.py`（`clone_resource_jar`，`output_format=resource/template`）
  - `vdbi_tool/vdbi/cli.py` 的 `clone` 子命令（`--format`、`--folder`、连接开关）
  - `vdbi_tool/vdbi/verify.py`（自动识别 11.0/10.2，多 dashboard 资源包）
  - `vdbi_tool/tests/test_repack.py`
