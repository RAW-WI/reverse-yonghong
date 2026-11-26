# AGENTS.md — 给 codex / 其他编码 agent 的入口

本仓库是「vividime（永洪 BI）报表逆向 + 报表生成器」。你的主要工作通常是：**把数据变成一页可导入的报表 jar**。

## 先读这个技能

完整能力都在 [`.claude/skills/vividime-report/SKILL.md`](.claude/skills/vividime-report/SKILL.md)：

- [`references/spec.md`](.claude/skills/vividime-report/references/spec.md) —— spec 全字段
- [`references/recipes.md`](.claude/skills/vividime-report/references/recipes.md) —— 可直接复制的配方
- [`references/pitfalls.md`](.claude/skills/vividime-report/references/pitfalls.md) —— 31 条坑（先查这里再动手）
- [`references/verification.md`](.claude/skills/vividime-report/references/verification.md) —— 验证 / 日志 / 错误码 / 反编译

## 产物目录（每页一个 `yonghong/`）

还原/新建一页时，把 **README.md（上下文卡）/ NOTES.md（决策日志）/ spec.json / build.sh / data / out / img**
全部放在 `<页面目录>/yonghong/`，让没有历史上下文的 agent 接手时能直接看懂。

**11.0 资源部署流程**（后续新页面默认）用 `<页面目录>/YONGHONG-BI/`：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli workspace11 "<页面目录>" --title "…" --table "…" --purpose "…"
PYTHONPATH=. python3 -m vdbi.cli build11 "<页面目录>/YONGHONG-BI/spec.json"
PYTHONPATH=. python3 -m vdbi.cli workspace11 "<页面目录>" --status
```

10.2 模板流程仍用默认：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli workspace "<页面目录>" --title "…" --table "…" --purpose "…" [--from examples/xxx.json]
PYTHONPATH=. python3 -m vdbi.cli workspace "<页面目录>" --status   # 体检：jar 是否比 spec 旧
```

细则见 [`references/workspace.md`](.claude/skills/vividime-report/references/workspace.md)。

## 挑样例

现有 spec 的分类索引在 [`examples/README.md`](examples/README.md)（| 我要做… | 直接抄 |）。
新页面最快路径：复制一张同类 ✅ 样例 → 改 `data.name`/`data.sql`/`columns`/坐标 → build → verify（本地再 import + 截图）。

## 两套环境（先看清在哪跑）

| 环境 | 有什么 | 能做什么 |
|---|---|---|
| **长安工厂平台**（默认交付目标） | 只有入口 `https://yonghong11.changan.com.cn`，用户浏览器登录后进入 BI 前端 | **只交付 jar**；导入/绑定数据源由用户手动做。不要脚本 import、不要无头浏览器点操作 |
| 本地开发机（可选） | 本地 BI `http://127.0.0.1:8090/bi/`、bihome、本机 MySQL(docker) | 可 build → verify → import → 截图，闭环自测 |

环境相关值全部外置：`--server/--user/--password`、`--bihome`、MySQL 命令；spec 里 `data.connection`/`connectionId` 是本机示例值，交付工厂时必须换或让用户导入后绑定。

## 最小工作流

**A. 交付工厂（默认，无本地 BI 也能做）**

```bash
cd vdbi_tool
python3 -m vdbi.cli build ../examples/xxx.json -o ../examples/out/xxx.jar
python3 -m vdbi.cli verify ../examples/out/xxx.jar        # ok=true, problems=[]
bash scripts/java_check.sh ../examples/out/xxx.jar     # 有 JDK 时追加
```

然后按 [`references/handoff.md`](.claude/skills/vividime-report/references/handoff.md) 交付：jar + spec + 建表/取数 SQL + 截图 + 「导入后绑定数据源」说明，**由用户手动导入**。

**B. 本地自测（有本地 BI 时）**

```bash
# 建表 + 数据（中文必须 utf8mb4）
docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime < examples/xxx-建表.sql
cd vdbi_tool
python3 -m vdbi.cli build ../examples/xxx.json -o ../examples/out/xxx.jar
python3 -m vdbi.cli verify ../examples/out/xxx.jar
python3 -m vdbi.cli import ../examples/out/xxx.jar --overwrite    # 只对本地 BI
```

打开 `http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db` 截图确认。

**C. 资源导出单页 → 完整资源部署包（11.0，免手写 spec）**

工厂「资源部署 → 资源导出」的单页 jar 自带 dashboard + 查询资产（SQL）+ 连接 + 主题/样式。
用 `clone --format resource` 直接产出可走「资源部署」导入的完整包（11.0 原生资产）：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli clone \
  "../报告页面/工厂已有页面导出/资源导出/工艺节拍.jar" \
  -o "../报告页面/工厂已有页面导出/资源导出/工艺节拍/yonghong/out/工艺节拍-部署.jar" \
  --format resource --name 工艺节拍-部署
```

单页源默认按完整闭包处理：保留依赖页、查询、两个连接、主题/样式，只改选中页面的名字/id。
默认页面名 `<源名>-live`；整包 jar 有多个选中页时用 `--page` 指定。导入走「资源部署」，由用户手动完成。
需要报告模板 live 版时用 `--format template`（不带连接）。详见 `vdbi_tool/README.md` §「从资源导出克隆完整页面」。

**D. spec → 原生 11.0 资源部署包（新页面默认）**

新页面从 spec 生成时，走 `build11`（不依赖 10.2 bihome，使用 `vdbi/bihome11` 的 11.0 donor）：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli build11 "<页面目录>/YONGHONG-BI/spec.json"
# 默认输出 <页面目录>/YONGHONG-BI/out/<页面名>.jar
```

- 产物：原生 11.0 `dashboard` + `Query-16897`（SQL/直连表）+ `Query-16903`（新动力 + 永洪填报）+ 主题/样式，
  `metaInfo(ptype=z, over=false)`，走「资源部署」导入。
- spec 包含 `data.mode=live`、`data.sql`（或 `data.table`+`schema`）、`data.columns` 和 `elements`。
  `resource_folder` 默认 `AI生成`，`data.folder` 默认页面名，查询参数按需声明。
- 多查询/多表：`data.queries=[…]`，元素用 `"query": <下标>` 绑定；页签/多表页用这个。
- 简单筛选默认用组件过滤。单个图表或表格的固定条件用 `filters:[{col,op,value}]`，用户切换维度用
  `filter_bar:true` 和 `barfilter`。查询 SQL 保持可独立预览。见[过滤配方](.claude/skills/vividime-report/references/recipes.md#0-110-无-sql-参数的过滤)。
- 支持：文本/柱/折线/堆叠柱/饼、表格、`filterlist`/`date`、参数控件、查询按钮、`filter_bar`；`tabs` 已支持。
- 连接默认两个都带；换工厂/版本后重跑 `PYTHONPATH=. python3 scripts/make_bihome11.py` 更新 donor 库。
- 详见 `vdbi_tool/README.md` §「原生 11.0 资源部署包」。

## 不允许违反的 8 条

1. 一次 `build` 对应一次导入：本地自测时 build 后必须紧跟 `import`；交工厂时 jar 必须与最终 spec 同源，禁止旧 jar 配新 spec。
2. 改 SQL 必须换 `data.name`（服务端不覆盖同名查询资产）。
3. SQL 显式列 + 中文别名，禁止 `select *`。
4. 过滤器 `col` 写**查询输出列名**。
5. `?{NAME}` 参数 `dtype` 用 2（字符串），不要 12。
6. MySQL 一律带 `--default-character-set=utf8mb4`。
7. **每页产物只放 `<页面目录>/yonghong/`（10.2 模板）或 `<页面目录>/YONGHONG-BI/`（11.0 资源部署）**（README/NOTES/spec/out/img），不要散落在 `examples/`；改完 spec 必须跑 `build.sh` 并在 `NOTES.md` 记一行。
8. **不要对工厂平台自动导入或自动点操作**：内网不允许随意新增模板；脚本只负责产出 jar，导入由用户手动完成，线上核对只做只读截图。

## 深度背景（改生成器或排查机制时读）

- `docs/报表开发手册.md` —— 全流程手册（含 §9 图表、§10 5min/超限/日期参数的实测结论）
- `docs/筛选组件实现.md` —— 筛选链路源码级解读（351→401→319→WHERE）
- `docs/逆向报告.md` —— 二进制格式与类索引
- `docs/Windows逆向环境.md` —— Windows 本机逆向工具链与已知坑
- `vdbi_tool/README.md` —— CLI 与模块说明
- `kb/factory/00-index.md` —— 工厂 95 个真实页面（11.0.6b）的实现逻辑知识库：元素/图表/筛选/版式/查询/配方，全部带 N/95 统计

## Windows 本机备忘

- `python3` 会被 Windows 商店的 0 字节别名挡住；用 `py` 代替
  （或在 设置 → 应用 → 应用执行别名 关闭 `python` / `python3`）。
- `vdbi build` 真实页面需要 `--bihome <bihome目录>`：组件模板来自 vividime 安装的
  `dashboard/__component__`，本机需从 Mac 拷一份。
- 本机未装 Docker/MySQL：`data.sql` 取数与 `vdbi import` 不可用；
  工厂交付路径仍然可用（只 build + verify，由用户手动导入）。

