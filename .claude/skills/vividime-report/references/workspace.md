# 产物目录规范：每页一个 `yonghong/`

**一句话**：还原/新建一页报表时，把「这一页需要的输入、生成的产物、为什么这么做」全部收进
`<页面目录>/yonghong/`，让**没有历史上下文的 agent** 打开目录就知道在干什么、改哪里。

```
<页面目录>/                      ← 上游资料原位不动（ThingWorx 文档、DDL、截图、SESSION_SUMMARY）
├── MS_FD_Parameter_Dependency.md
├── DDL_dws_*.sql
└── yonghong/                    ← 本页全部工作内容
    ├── README.md                ← 上下文卡（接手先读它）
    ├── NOTES.md                 ← 决策 / 坑 / 待办（追加）
    ├── spec.json                ← 生成器输入（唯一真源）
    ├── build.sh                 ← build + verify (+java_check)
    ├── data/                    ← 建表/取数 SQL、样例数据
    ├── out/                     ← jar 产物
    └── img/                     ← 截图（渲染 / 筛选前后 / 超限标红）
```

## 为什么这样放

| 痛点 | 这样放之后 |
|---|---|
| 换 agent 接手，不知道上一个人做到哪 | `README.md` §4「当前状态」+ `NOTES.md`「待办」 |
| jar 散落在 `examples/out/`，和生产页面对不上号 | jar 就在本页 `out/`，`README.md` 写清页面名与表 |
| 上游文档（ThingWorx 页面说明/DDL）与产物脱节 | 同目录相邻：`../MS_FD_*.md` + `yonghong/` |
| 改了 SQL 忘了换 `data.name`、忘了重 build | `build.sh` 一键 + `NOTES.md` 强制记录 |
| 不知道页面是怎么来的（哪些 tab/图表/筛选） | `README.md` §3「元素清单」写上游控件 → 本地元素的对应 |

## 怎么建

仓库内（`vdbi_tool/` 目录下执行，或让脚本带上 `PYTHONPATH`）：

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli workspace \
  "../jdy-main/铸造五/THINGWORX/参数优化/工艺参数与质量相关性分析" \
  --title "工艺参数与质量相关性分析" \
  --table "dws_fd5_parameter_dependency_d_full" \
  --purpose "按机型/设备/参数看工艺参数与质量的相关性" \
  --from examples/p111_capacity_match.json      # 可选：抄一份同类 spec 当起点
```

会生成 `README.md`（含上游文件清单、目标表、占位元素清单）、`NOTES.md`、`spec.json`、`build.sh`、`data/out/img/`。
`--status` 可体检：文件齐不齐、`out/*.jar` 是否比 `spec.json` 旧。

## 谁负责更新什么

| 时机 | 更新 |
|---|---|
| 开工 | `NOTES.md` 追加「## YYYY-MM-DD 开工」：目标、当前数据是否可用、第一步做什么 |
| 每次改 spec 后 | 跑 `build.sh`；把「改了什么/为什么」追加到 `NOTES.md` |
| 打通一个 Tab / 一个元素 | 更新 `README.md` §3 的对应行 + §4 状态表 |
| 发现坑 | `NOTES.md` 记「现象 → 根因 → 修法」；通用坑同步到 skill 的 `pitfalls.md` |
| 交付前 | `README.md` §4 全绿 + `img/` 有截图 + `out/*.jar` 与 spec 同源 |

## README 的固定骨架（8 节）

1. 这是什么（页面名、上游原型、目标平台、目的）
2. 数据（目标表、查询、连接、建表脚本）
3. 页面结构（上游控件 → 本地元素的对应表）
4. 当前状态（spec / 渲染 / 筛选 / 导入 四项）
5. 怎么改（加列、改布局、改筛选三类最常见需求）
6. 怎么生成 + 验证（本地自测 vs 工厂交付两条路）
7. 产物清单
8. 接手检查单（git log → NOTES 待办 → 跑 build.sh → 再动 spec）

## 版本库注意事项

上游页面目录（如 `jdy-main/`）常被 `.gitignore` 忽略，`yonghong/` 会随之不进版本库——
此时 `README.md` §8 检查单第 1 步跳过 `git log`，以 `NOTES.md` 为唯一变更记录。
若希望产物入库，在 `.gitignore` 里放行：`!jdy-main/**/yonghong/`（jar 较大时可只放行 `spec.json`/`README.md`/`NOTES.md`）。

## 11.0 资源部署流程

新页面默认走工厂 11.0「资源部署」：工作区使用 `yonghong/`，生成器使用 `build11`。已有 `YONGHONG-BI/` 目录仍可按原路径维护。

```bash
cd vdbi_tool
PYTHONPATH=. python3 -m vdbi.cli workspace "<页面目录>" --dir-name yonghong --builder build11 --title "…" --table "…" --purpose "…"
bash "<页面目录>/yonghong/build.sh"
```

直接使用 `build11` 时，为避免默认路径落到其他目录，应显式传入 `-o "<页面目录>/yonghong/out/<页面名>.jar"`。

- 产物是原生 11.0 dashboard/query/connection 的资源部署包，不是 10.2 模板 jar。
- spec 的 `data.mode` 必须是 `live`；`resource_folder` 默认 `AI生成`；连接默认带 `新动力` + `永洪填报`。
- README/NOTES/spec/build.sh 及 data/out/img 保留在页面工作区；`build.sh` 调用 `build11` + `verify`。

## 与其他规范的关系

- **交付**：工厂只能人工导入，清单见 [handoff.md](handoff.md)；本目录的 `out/*.jar` + `README.md` 就是交付物。
- **样例**：跨页复用的通用样例仍在仓库 `examples/`（索引 `examples/README.md`）；`yonghong/` 只放**这一页**的东西。
- **上下文卡不是文档**：README 里只写结论与指针，机制细节链到 `docs/报表开发手册.md`、`docs/筛选组件实现.md`。

## 迁移已有页面

老页面（产物在 `examples/out/`、spec 在 `examples/`）如果还要继续用：

1. 建 `yonghong/`；
2. 把对应 spec 复制进来并改 `name`；
3. `README.md` §2/§3 填上表与元素；
4. `NOTES.md` 写一条「从 examples/xxx.json 迁移」；
5. 之后只改 `yonghong/spec.json`，`examples/` 里那份标记为「参考」。
