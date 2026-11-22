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
bash ../scripts/java_check.sh ../examples/out/xxx.jar     # 有 JDK 时追加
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

## 不允许违反的 8 条

1. 一次 `build` 对应一次导入：本地自测时 build 后必须紧跟 `import`；交工厂时 jar 必须与最终 spec 同源，禁止旧 jar 配新 spec。
2. 改 SQL 必须换 `data.name`（服务端不覆盖同名查询资产）。
3. SQL 显式列 + 中文别名，禁止 `select *`。
4. 过滤器 `col` 写**查询输出列名**。
5. `?{NAME}` 参数 `dtype` 用 2（字符串），不要 12。
6. MySQL 一律带 `--default-character-set=utf8mb4`。
7. **每页产物只放 `<页面目录>/yonghong/`**（README/NOTES/spec/out/img），不要散落在 `examples/`；改完 spec 必须跑 `build.sh` 并在 `NOTES.md` 记一行。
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
