"""页面工作区（yonghong/）——把一页报表的「输入、产物、上下文」收进同一个目录。

约定：每个要还原/新建的页面，都在其页面目录下建一个 `yonghong/` 子目录，
里面放**这一页**需要的全部东西（spec、SQL、jar、截图、上下文卡、决策记录），
让没有历史上下文的 agent 也能一眼看懂：在做什么、做到哪、下一步能改什么。

    <页面目录>/yonghong/
      README.md     上下文卡（目标/上游/数据/结构/状态/怎么改/怎么验证）
      NOTES.md      决策与变更日志（追加写：为什么这么选、踩了什么坑）
      spec.json     生成器输入（唯一真源）
      build.sh      build + verify (+java_check) 一键命令
      data/         建表/取数 SQL、样例数据
      out/          jar 产物
      img/          截图（渲染、筛选前后、超限标红…）

用法：
    python3 -m vdbi.cli workspace <页面目录> --title "…" --page-name "…" --table "…"
"""

from __future__ import annotations

import json
import os
import re
import time

WORKDIR = "yonghong"

README_TMPL = """# {title} —— vividime（永洪）还原工作区

> 这页的**全部**输入、产物、上下文都在本目录（`{rel}/`）。
> 换一个 agent/人接手时：先读本文件 → 再看 `NOTES.md` → 然后只改 `spec.json`。

## 1. 这是什么

- 页面名称（BI 里显示）：`{page_name}`
- 来源（上游原型）：{upstream}
- 目标平台：长安工厂 `https://yonghong11.changan.com.cn`（内网，人工导入；本机自测见下）
- 目的：{purpose}

## 2. 数据

| 项 | 值 |
|---|---|
| 目标表（湖/数仓） | `{table}` |
| 本页查询 | 见 `spec.json` 的 `data.sql`（改 SQL 必须同时改 `data.name`） |
| 连接 | 本机示例：`___CONNECTION___/vividime/dataphin湖仓结果数据`（导入工厂后需绑定贵方数据源） |
| 建表/取数脚本 | {sql_files} |

## 3. 页面结构（元素清单）

{elements}

## 4. 当前状态

| 项 | 状态 |
|---|---|
| spec | {state_spec} |
| 本地渲染 | {state_render} |
| 筛选/参数 | {state_filter} |
| 导入 | {state_import} |

> 已知限制 / 未完成项：写在 `NOTES.md` 的「待办」里，本表只放结论。

## 5. 怎么改（最常见的三类需求）

1. **加列/改列**：改 `spec.json` 的 `data.sql`（带中文别名）+ `data.columns` + 表格 `columns`；**换 `data.name`**（服务端不覆盖同名查询）。
2. **改布局/加元素**：改 `elements`（坐标/尺寸/标题）；元素类型与字段见
   `.claude/skills/vividime-report/references/spec.md`。
3. **改筛选/参数**：抄 `.claude/skills/vividime-report/references/recipes.md` 对应配方；
   过滤器列名必须写**查询输出列名**。

## 6. 怎么生成 + 验证

```bash
cd {vdbi_rel}
python3 -m vdbi.cli build {spec_rel} -o {jar_rel}
python3 -m vdbi.cli verify {jar_rel}          # ok=true, problems=[]
```

- **本机自测**（有本地 BI 时）：`python3 -m vdbi.cli import {jar_rel} --overwrite` 后打开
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
"""

NOTES_TMPL = """# NOTES —— {title}

> 追加式记录：**为什么**这么选、踩了什么坑、下一步能改什么。
> 格式：`## YYYY-MM-DD 主题` + 3~6 行结论（不要贴大段日志）。

## {today} 建立工作区

- 目录约定：本页所有输入/产物都在 `{rel}/`。
- spec 初始状态：{spec_state}
- 下一步：{next}
"""

BUILD_SH_TMPL = """#!/usr/bin/env bash
# 一键：生成 + 结构校验（+ 有 JDK 时做真实类注册校验）
set -euo pipefail
cd "$(dirname "$0")/.."
SPEC="spec.json"
JAR="out/{jar_name}"

(cd ../vdbi_tool 2>/dev/null || cd ../../../../vdbi_tool) # 允许从仓库任意深度调用
python3 -m vdbi.cli build "$SPEC" -o "$JAR"
python3 -m vdbi.cli verify "$JAR"
if [ -f scripts/java_check.sh ]; then bash scripts/java_check.sh "$JAR" || true; fi
echo "OK: $JAR"
"""

SPEC_TMPL = {
    "name": "{page_name}",
    "data": {
        "name": "{query_name}",
        "mode": "live",
        "sql": "select t.col_a as 维度, sum(t.col_b) as 度量\nfrom {table} t\ngroup by t.col_a\norder by 1",
        "columns": [
            {"name": "维度", "logical": "string"},
            {"name": "度量", "logical": "number"},
        ],
        "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
        "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
    },
    "elements": [
        {"kind": "text", "name": "标题", "text": "{title}", "font_size": 18,
         "pos": [16, 10], "size": [860, 34]},
        {"kind": "chart", "name": "图表1", "chart": "bar",
         "x": ["维度"], "y": [{"col": "度量", "color": "#2F7ED8"}],
         "pos": [16, 56], "size": [860, 380]},
    ],
}


def _rel(path: str, start: str) -> str:
    try:
        return os.path.relpath(path, start)
    except ValueError:
        return path


def _scan_upstream(page_dir: str, skip: str = WORKDIR):
    """页面目录里除工作区目录以外的资料文件（DDL/MD/截图…）。"""
    out = []
    for name in sorted(os.listdir(page_dir)):
        if name == skip:
            continue
        full = os.path.join(page_dir, name)
        if os.path.isfile(full):
            out.append(name)
    return out


def init_workspace(page_dir: str, title: str = "", page_name: str = "",
                   table: str = "", purpose: str = "", sql_files=None,
                   elements=None, state=None, from_spec: str = "", force: bool = False,
                   dir_name: str = WORKDIR, builder: str = "build"):
    """在 page_dir 下创建（或补全）工作区，返回创建的文件列表。

    ``dir_name`` defaults to ``yonghong``; the 11.0 resource-deployment workflow
    uses ``YONGHONG-BI`` and ``builder="build11"``.
    """
    page_dir = os.path.abspath(page_dir)
    if not os.path.isdir(page_dir):
        raise SystemExit(f"页面目录不存在：{page_dir}")
    dir_name = dir_name or WORKDIR
    work = os.path.join(page_dir, dir_name)
    os.makedirs(work, exist_ok=True)

    title = title or os.path.basename(page_dir)
    page_name = page_name or title
    once = time.strftime("%Y-%m-%d")
    upstream_files = _scan_upstream(page_dir, skip=dir_name)
    upstream = "、".join(f"`{n}`" for n in upstream_files) if upstream_files else "（待补：ThingWorx 原型截图 / 页面文档）"
    sql_files = sql_files or "（待补）"
    elements = elements or "（待补：从上游页面的图表/表格清单逐项落到 `spec.json`）"
    state = state or {}

    created = []

    def write(name: str, content: str):
        path = os.path.join(work, name)
        if os.path.exists(path) and not force:
            return path
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        created.append(name)
        return path

    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # vdbi_tool/
    repo_root = os.path.dirname(repo)
    spec_rel = _rel(os.path.join(work, "spec.json"), repo)
    jar_rel = _rel(os.path.join(work, "out", f"{page_name}.jar"), repo)
    vdbi_rel = _rel(repo, work)

    readme = README_TMPL.format(
        title=title, page_name=page_name, rel=dir_name, upstream=upstream,
        purpose=purpose or "（待补：一句话说明这页要回答什么业务问题）",
        table=table or "（待补）", sql_files=sql_files, elements=elements,
        state_spec=state.get("spec", "骨架（需替换 SQL/列/元素）"),
        state_render=state.get("render", "未验证"),
        state_filter=state.get("filter", "未实现"),
        state_import=state.get("import", "未导入"),
        vdbi_rel=vdbi_rel, spec_rel=spec_rel, jar_rel=jar_rel,
    )
    if builder == "build11":
        readme = readme.replace(
            "| 连接 | 本机示例：`___CONNECTION___/vividime/dataphin湖仓结果数据`（导入工厂后需绑定贵方数据源） |",
            "| 连接 | 工厂 `新动力`（默认）；需要 Oracle 填报表时写 `永洪填报` |")
        readme = readme.replace(
            "python3 -m vdbi.cli build {spec_rel} -o {jar_rel}".format(spec_rel=spec_rel, jar_rel=jar_rel),
            "python3 -m vdbi.cli build11 {spec_rel} -o {jar_rel}".format(spec_rel=spec_rel, jar_rel=jar_rel))
        readme = readme.replace(
            "- **交付工厂**：只交 `out/*.jar` + 本 README + spec；由用户手动导入并绑定数据源",
            "- **交付工厂**：只交 `out/*.jar` + 本 README + spec；走「资源部署」由用户手动导入")
        readme = readme.replace(
            "`http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db`",
            "`资源部署` 导入后的页面（11.0 dashboard）")
        readme = re.sub(
            r"- \*\*本机自测\*\*.*?img/`。\n",
            "- **本机自测**：本机 10.2 BI 不能解析 11.0 资源包；请直接交工厂「资源部署」"
            "手动导入，导入后把截图存到 `img/`。\n",
            readme, flags=re.S)
    write("README.md", readme)
    write("NOTES.md", NOTES_TMPL.format(
        title=title, rel=dir_name, today=once,
        spec_state=("复制自 " + from_spec) if from_spec else "新建骨架",
        next=("按 README §5 改 spec，然后跑 build.sh（build11 → 资源部署包）"
              if builder == "build11" else "按 README §5 改 spec，然后跑 build.sh"),
    ))

    spec_path = os.path.join(work, "spec.json")
    if from_spec:
        src = from_spec if os.path.isabs(from_spec) else os.path.join(repo_root, from_spec)
        if not os.path.exists(src):
            raise SystemExit(f"--from 文件不存在：{src}")
        if not (os.path.exists(spec_path) and not force):
            with open(src, encoding="utf-8") as f:
                spec = json.load(f)
            spec["name"] = page_name
            with open(spec_path, "w", encoding="utf-8") as f:
                json.dump(spec, f, ensure_ascii=False, indent=2)
            created.append("spec.json")
    elif not (os.path.exists(spec_path) and not force):
        spec = json.loads(json.dumps(SPEC_TMPL))
        spec["name"] = page_name
        spec["data"]["name"] = f"{page_name}查询"
        spec["data"]["sql"] = spec["data"]["sql"].replace("{table}", table or "vividime.xxx")
        spec["elements"][0]["text"] = title
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
        created.append("spec.json")

    if builder == "build11" and "spec.json" in created:
        with open(spec_path, encoding="utf-8") as f:
            spec = json.load(f)
        spec["resource_folder"] = "AI生成"
        spec.setdefault("data", {})
        spec["data"]["connection"] = "新动力"
        spec["data"]["folder"] = page_name
        spec["data"].pop("connectionId", None)
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)

    build_sh = os.path.join(work, "build.sh")
    if not os.path.exists(build_sh) or force:
        try:
            repo_depth = os.path.relpath(repo_root, work)
        except ValueError:
            # page dir and repo on different Windows drives
            repo_depth = repo_root
        repo_depth = repo_depth.replace("\\", "/")
        cmd = "build11" if builder == "build11" else "build"
        content = f"""#!/usr/bin/env bash
# 一键：生成 + 结构校验（有 JDK 时追加真实类注册校验）
set -euo pipefail
cd "$(dirname "$0")"
python3 -m vdbi.cli {cmd} spec.json -o out/{page_name}.jar
python3 -m vdbi.cli verify out/{page_name}.jar
if [ -f {repo_depth}/scripts/java_check.sh ] && command -v java >/dev/null; then
  bash {repo_depth}/scripts/java_check.sh out/{page_name}.jar || true
fi
"""
        # vdbi 模块不在本目录：把仓库根加入 PYTHONPATH
        content = content.replace(
            "python3 -m vdbi.cli",
            f'PYTHONPATH="{repo_depth}/vdbi_tool${{PYTHONPATH:+:$PYTHONPATH}}" python3 -m vdbi.cli')
        with open(build_sh, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(build_sh, 0o755)
        created.append("build.sh")

    for sub in ("data", "out", "img"):
        d = os.path.join(work, sub)
        os.makedirs(d, exist_ok=True)
        keep = os.path.join(d, ".gitkeep")
        if not os.path.exists(keep):
            open(keep, "w").close()
            created.append(f"{sub}/.gitkeep")

    return work, created


def workspace_status(page_dir: str, dir_name: str = WORKDIR) -> dict:
    """快速体检：文件齐不齐、jar 是否比 spec 新。"""
    work = os.path.join(os.path.abspath(page_dir), dir_name)
    info = {"workdir": work, "exists": os.path.isdir(work), "problems": []}
    if not info["exists"]:
        info["problems"].append(f"{dir_name}/ 不存在，先跑 vdbi.cli workspace")
        return info
    for need in ("README.md", "spec.json", "NOTES.md"):
        if not os.path.exists(os.path.join(work, need)):
            info["problems"].append(f"缺 {need}")
    spec = os.path.join(work, "spec.json")
    jars = []
    out = os.path.join(work, "out")
    if os.path.isdir(out):
        jars = [os.path.join(out, n) for n in os.listdir(out) if n.endswith(".jar")]
    info["jars"] = jars
    if jars and os.path.exists(spec):
        if os.path.getmtime(jars[0]) < os.path.getmtime(spec):
            info["problems"].append("jar 比 spec 旧（spec 改了没重新生成）")
    if not jars:
        info["problems"].append("out/ 里还没有 jar")
    return info
