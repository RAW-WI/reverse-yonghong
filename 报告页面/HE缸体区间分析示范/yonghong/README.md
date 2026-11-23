# HE缸体区间分析示范 —— vividime（永洪）还原工作区

> 这页的**全部**输入、产物、上下文都在本目录（`yonghong/`）。
> 换一个 agent/人接手时：先读本文件 → 再看 `NOTES.md` → 然后只改 `spec.json`。

## 1. 这是什么

- 页面名称（BI 里显示）：`HE缸体区间分析示范`
- 来源（上游原型）：（待补：ThingWorx 原型截图 / 页面文档）
- 目标平台：长安工厂 `https://yonghong11.changan.com.cn`（内网，人工导入；本机自测见下）
- 目的：验证两个筛选器驱动两图一表

## 2. 数据

| 项 | 值 |
|---|---|
| 目标表（湖/数仓） | `vdbi_demo_he_ranges.ads_fd5_parameter_dependency_detail_d_full` |
| 每行粒度、唯一键 | （待填，注明同一事实是否会在多图或多维度下重复） |
| 筛选范围与度量口径 | （待填，标明分子/分母、单位、空值规则和一组期望结果） |
| 本页查询 | 见 `spec.json` 的 `data.sql`（改 SQL 必须同时改 `data.name`） |
| 连接 | 本机示例：`___CONNECTION___/vividime/dataphin湖仓结果数据`（导入工厂后需绑定贵方数据源） |
| 建表/取数脚本 | （待补） |

## 3. 页面结构（元素清单）

（待补：从上游页面的图表/表格清单逐项落到 `spec.json`）

## 4. 当前状态

| 项 | 状态 |
|---|---|
| spec | 骨架（需替换 SQL/列/元素） |
| 本地渲染 | 未验证 |
| 筛选/参数 | 未实现 |
| 导入 | 未导入 |

> 已知限制 / 未完成项：写在 `NOTES.md` 的「待办」里，本表只放结论。

## 5. 怎么改（最常见的三类需求）

1. **加列/改列**：改 `spec.json` 的 `data.sql`（带中文别名）+ `data.columns` + 表格 `columns`；**换 `data.name`**（服务端不覆盖同名查询）。
2. **改布局/加元素**：改 `elements`（坐标/尺寸/标题）；元素类型与字段见
   `.claude/skills/vividime-report/references/spec.md`。
3. **改筛选/参数**：抄 `.claude/skills/vividime-report/references/recipes.md` 对应配方；
   过滤器列名必须写**查询输出列名**。

## 6. 怎么生成 + 验证

```bash
bash build.sh
```

- 有最终 ADS MySQL 建表文件时，在 `vdbi_tool/` 执行 `python3 -m vdbi.cli preflight "../报告页面/HE缸体区间分析示范/yonghong/spec.json" --ddl "<DDL 路径>"`。可选依赖见该目录的 `requirements-preflight.txt`。
- **本机自测**（有本地 BI 时）：在 `vdbi_tool/` 执行 `python3 -m vdbi.cli import "../报告页面/HE缸体区间分析示范/yonghong/out/HE缸体区间分析示范.jar" --overwrite` 后打开
  `http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db` 截图，存到 `img/`。
- **交付工厂**：只交 `out/*.jar` + 本 README + spec；由用户手动导入并绑定数据源
  （清单见 `.claude/skills/vividime-report/references/handoff.md`）。
- ⚠️ 不要对工厂平台自动 `import`、不要用无头浏览器点提交/新建。

## 7. 产物清单

| 文件 | 说明 |
|---|---|
| `spec.json` | 生成器输入（唯一真源） |
| `out/*.jar` | 可导入产物 |
| `img/*.png` | 截图证据 |
| `data/*.sql` | 建表/取数脚本 |
| `NOTES.md` | 决策、坑、待办（追加） |

## 8. 接手检查单

1. `git log -3 -- .` 看最近改了什么（若本页目录被 .gitignore 忽略则跳这一步，只看 `NOTES.md`）；
2. `NOTES.md` 的「待办」里有没有与你任务冲突的项；
3. 跑一遍 `build.sh`，确认 `verify` 仍 `ok=true`；
4. 再动 spec；改完把结论追加到 `NOTES.md`。
