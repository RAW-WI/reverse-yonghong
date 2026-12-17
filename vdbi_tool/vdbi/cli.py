"""Command line interface: ``python -m vdbi <command>``."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from . import build, inspect as insp
from . import workspace as workspace_mod


def cmd_learn(args):
    from . import catalog, kb, kbdoc

    home = os.path.join(args.bihome, "dashboard")
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "kb"))
    first = kb.build(base)
    kbdoc.build(base)
    second = catalog.main(home, base)
    print(json.dumps({"fields": {k: len(v) if isinstance(v, (list, dict)) else v
                                 for k, v in first.items()},
                      "pages": second}, ensure_ascii=False, indent=1))


def cmd_build(args):
    spec = json.load(open(args.spec, "r", encoding="utf-8-sig"))
    report = None
    if args.ddl:
        report = _preflight_report(spec, args.ddl, args.database)
        if not report["ok"]:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1
    if args.out:
        spec.setdefault("_out", args.out)
    out = args.out or (spec["name"] + ".jar")
    result = build.build_jar(spec, out, args.bihome)
    if report is not None:
        result["preflight"] = report
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_inspect(args):
    print(insp.describe(args.path))


def cmd_data(args):
    """Emit a ``data`` block for a spec from a TSV/CSV export."""
    header, rows = build.load_rows(args.tsv)
    columns = build.infer_columns(header, rows)
    if args.no_header:
        columns = [{"name": "c%d" % i, "label": "c%d" % i, "type": "string", "dim": True}
                   for i in range(len(header))]
    block = {"name": args.name, "columns": columns, "rows": rows}
    print(json.dumps(block, ensure_ascii=False, indent=2))


def cmd_rewrite(args):
    """Re-serialise every binary entry of a jar (round-trip proof / re-pack)."""
    import zipfile

    from . import g5io as G

    changed = []
    with zipfile.ZipFile(args.src) as zf, zipfile.ZipFile(args.dst, "w", zipfile.ZIP_DEFLATED) as out:
        for name in zf.namelist():
            data = zf.read(name)
            if name == "metaInfo" or name.startswith("Dashboard-"):
                rebuilt = G.serialize(G.parse(data))
                if rebuilt != data:
                    changed.append(name)
                data = rebuilt
            info = zipfile.ZipInfo(name, date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.flag_bits |= 0x800
            info.external_attr = 0o600 << 16
            out.writestr(info, data)
    print(json.dumps({"src": args.src, "dst": args.dst, "entries_changed": changed,
                      "identical": not changed}, ensure_ascii=False, indent=2))


def cmd_example(args):
    print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))


def cmd_import(args):
    """Upload a jar to a running BI server and import it (the product's own RPC)."""
    from . import importsv

    try:
        result = importsv.import_jar(args.jar, server=args.server, user=args.user,
                                     password=args.password, overwrite=args.overwrite,
                                     desktop_account=args.desktop_account,
                                     desktop_password=args.desktop_password)
    except importsv.ImportError_ as exc:
        print(json.dumps({"ok": False, "code": exc.code, "detail": exc.detail},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


def cmd_rebuild(args):
    """一步：spec → jar → verify（自动判断 10.2/11.0），并打印各步耗时。"""
    import time

    from . import verify

    t0 = time.perf_counter()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
    if args.ddl:
        report = _preflight_report(spec, args.ddl, args.database)
        if not report["ok"]:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1
    name = spec.get("name") or "page"
    out = args.out
    if not out:
        spec_dir = os.path.dirname(os.path.abspath(args.spec))
        if os.path.basename(spec_dir).lower() in ("yonghong", "yonghong-bi"):
            out = os.path.join(spec_dir, "out", name + ".jar")
        else:
            out = os.path.join(spec_dir, "YONGHONG-BI", "out", name + ".jar")
    profile = args.profile
    if profile == "auto":
        profile = "11" if ("resource_folder" in spec or "board" in spec
                           or "indicator" in spec) else "10"
    t1 = time.perf_counter()
    try:
        if profile == "11":
            from . import build11 as builder11
            result = builder11.build11_jar(spec, out, donor_jar=args.donor,
                                           bihome=args.bihome11, folder=args.folder)
        else:
            result = build.build_jar(spec, out, args.bihome)
    except (ValueError, FileNotFoundError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    t2 = time.perf_counter()
    report = verify.verify_jar(out)
    t3 = time.perf_counter()
    result = dict(result)
    result["verify"] = {"ok": report.get("ok"), "problems": report.get("problems", [])}
    result["timings_s"] = {"build": round(t2 - t1, 3), "verify": round(t3 - t2, 3),
                           "total": round(t3 - t0, 3)}
    result["ok"] = bool(report.get("ok"))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


def cmd_verify(args):
    from . import verify

    report = verify.verify_jar(args.path)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def _preflight_report(spec, ddl_path, database):
    try:
        from . import preflight
    except ModuleNotFoundError as exc:
        if exc.name != "sqlglot":
            raise
        return {"ok": False, "problems": ["请在当前 Python 环境安装 vdbi_tool/requirements-preflight.txt"]}
    try:
        ddl = Path(ddl_path).read_text(encoding="utf-8")
        return preflight.check(spec, ddl, database)
    except (OSError, ValueError, KeyError, TypeError, preflight.SqlglotError) as exc:
        return {"ok": False, "problems": [str(exc)]}


def cmd_theme(args):
    import json as _json
    from . import theming
    d = theming.describe()
    if args.json:
        print(_json.dumps(d, ensure_ascii=False, indent=2))
        return 0
    if not d["config"]:
        print("theme.json: (none — built-in defaults)")
    else:
        print("theme.json: %s" % d["config"])
    if d["name"]:
        print("name: %s" % d["name"])
    print("local (10.2): themeId=%s path=%s file=%s" % (
        d["local"]["themeId"], d["local"]["themePath"] or "-", d["local"]["themeFile"] or "-"))
    print("factory (11.0): themeId=%s path=%s file=%s" % (
        d["factory"]["themeId"] or "-", d["factory"]["themePath"] or "-",
        d["factory"]["themeFile"] or "-"))
    return 0


def cmd_preflight(args):
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        report = _preflight_report(spec, args.ddl, args.database)
    except (OSError, ValueError) as exc:
        report = {"ok": False, "problems": [str(exc)]}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def cmd_build11(args):
    """spec → 11.0 资源部署包（原生 11.0 dashboard/query/connection）。"""
    from . import build11

    spec = json.load(open(args.spec, "r", encoding="utf-8-sig"))
    report = None
    if args.ddl:
        report = _preflight_report(spec, args.ddl, args.database)
        if not report["ok"]:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1
    name = spec.get("name") or "page"
    out = args.out
    if not out:
        spec_dir = os.path.dirname(os.path.abspath(args.spec))
        if os.path.basename(spec_dir).lower() in ("yonghong", "yonghong-bi"):
            out = os.path.join(spec_dir, "out", name + ".jar")
        else:
            out = os.path.join(spec_dir, "YONGHONG-BI", "out", name + ".jar")
    try:
        result = build11.build11_jar(
            spec, out, donor_jar=args.donor, bihome=args.bihome11, folder=args.folder)
    except (ValueError, FileNotFoundError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    result["ok"] = True
    if report is not None:
        result["preflight"] = report
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_clone(args):
    """资源导出整包 → 单页 live 查询模板 jar。"""
    from . import repack

    if args.without_connections:
        with_connections = False
    elif args.with_connections:
        with_connections = True
    else:
        with_connections = None
    try:
        result = repack.clone_resource_jar(
            args.src, args.out, page=args.page, name=args.name,
            preview=args.preview, with_connections=with_connections,
            output_format=args.format, folder=args.folder,
        )
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    result["ok"] = True
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_workspace(args):
    """页面工作区：把「输入 / 产物 / 上下文」收进 <页面目录>/yonghong/。"""
    if args.status:
        info = workspace_mod.workspace_status(args.page_dir, dir_name=args.dir_name)
        info["ok"] = bool(info["exists"]) and not info["problems"]
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0 if info["ok"] else 1
    work, created = workspace_mod.init_workspace(
        args.page_dir,
        title=args.title or "",
        page_name=args.page_name or "",
        table=args.table or "",
        purpose=args.purpose or "",
        from_spec=args.from_spec or "",
        force=args.force,
        dir_name=args.dir_name,
        builder=args.builder,
        board=getattr(args, "board", "") or "",
        indicator=getattr(args, "indicator", "") or "",
    )
    print(json.dumps({
        "ok": True, "workdir": work, "created": created,
        "builder": args.builder,
        "next": ["改 spec.json 的 data.sql / columns / elements",
                 "跑 %s/build.sh 生成 out/*.jar" % args.dir_name,
                 "资源部署包由用户在工厂「资源部署」手动导入"],
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="vdbi", description="Build vividime dashboard jars from JSON specs")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build", help="build a page jar from a JSON spec")
    p.add_argument("spec")
    p.add_argument("-o", "--out", default=None)
    p.add_argument("--bihome", default=build.DEFAULT_BIHOME)
    p.add_argument("--ddl", help="构建前使用 MySQL ADS DDL 预检")
    p.add_argument("--database", help="预检未限定库名的表时使用的 MySQL 库")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("build11", help="build a native 11.0 resource-deployment bundle from a JSON spec")
    p.add_argument("spec")
    p.add_argument("-o", "--out", default=None,
                   help="输出 jar；在 yonghong 或 YONGHONG-BI 内默认输出至其 out/ 目录")
    p.add_argument("--folder", default=None,
                   help="资源目录（相对 R2-按项目/R2_P010 HE三期可视化开发项目/），默认 外部导入/<本地|工厂>/<板块>/<指标名称>_<yyyymmdd>")
    p.add_argument("--donor", default=None, help="11.0 donor 资源导出 jar（默认工厂整包）")
    p.add_argument("--bihome11", default=None, help="11.0 donor 库目录（默认 vdbi/bihome11）")
    p.add_argument("--ddl", help="构建前使用 MySQL ADS DDL 预检")
    p.add_argument("--database", help="预检未限定库名的表时使用的 MySQL 库")
    p.set_defaults(func=cmd_build11)

    p = sub.add_parser("rebuild", help="spec → jar → verify 一步到位（自动判断 10.2/11.0），打印耗时")
    p.add_argument("spec")
    p.add_argument("-o", "--out", default=None)
    p.add_argument("--profile", choices=["auto", "10", "11"], default="auto")
    p.add_argument("--bihome", default=build.DEFAULT_BIHOME)
    p.add_argument("--bihome11", default=None)
    p.add_argument("--donor", default=None)
    p.add_argument("--folder", default=None)
    p.add_argument("--ddl", default=None)
    p.add_argument("--database", default=None)
    p.set_defaults(func=cmd_rebuild)

    p = sub.add_parser("learn", help="re-mine the shipped pages into kb/ (fields + catalogue)")
    p.add_argument("--bihome", default=build.DEFAULT_BIHOME)
    p.set_defaults(func=cmd_learn)

    p = sub.add_parser("inspect", help="dump a jar / .db / .sqry / .conn")
    p.add_argument("path")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("data", help="turn a TSV/CSV file into a spec data block")
    p.add_argument("tsv")
    p.add_argument("--name", default="查询1")
    p.add_argument("--no-header", action="store_true")
    p.set_defaults(func=cmd_data)

    p = sub.add_parser("rewrite", help="re-serialise a jar's binary entries (round-trip proof)")
    p.add_argument("src")
    p.add_argument("dst")
    p.set_defaults(func=cmd_rewrite)

    p = sub.add_parser("example", help="print an example spec")
    p.set_defaults(func=cmd_example)

    p = sub.add_parser("theme", help="show the project theme config (repo root theme.json)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_theme)

    p = sub.add_parser("preflight", help="按 MySQL ADS DDL 离线检查 SQL 输出与页面绑定")
    p.add_argument("spec")
    p.add_argument("--ddl", required=True, help="最终出湖表结构，支持 MySQL CREATE TABLE / VIEW")
    p.add_argument("--database", help="未带库名时使用的 MySQL 库")
    p.set_defaults(func=cmd_preflight)

    p = sub.add_parser("verify", help="re-parse a generated jar and check its structure")
    p.add_argument("path")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("clone",
                       help="clone a selected page from a resource-export jar into a live-query template jar")
    p.add_argument("src", help="资源导出 jar（管理系统 → 资源部署 → 资源导出）")
    p.add_argument("-o", "--out", required=True, help="输出模板 jar")
    p.add_argument("--page", default=None, help="页面名/路径片段；默认取 selected=true 的页面")
    p.add_argument("--name", default=None, help="新页面名；默认 <源页面名>-live（避免覆盖源页面）")
    p.add_argument("--format", choices=("resource", "template"), default="resource",
                   help="resource=资源部署完整包（默认，11.0）；template=报告模板 live jar")
    p.add_argument("--folder", default=None,
                   help="resource 格式的目标目录（相对 R2-按项目/R2_P010 HE三期可视化开发项目/）；默认沿用源页面目录")
    p.add_argument("--preview", default=None, help="template 格式：template_path/<pageId>.png 缩略图")
    p.add_argument("--with-connections", action="store_true",
                   help="强制复制连接资产（resource 默认复制；template 默认不复制）")
    p.add_argument("--without-connections", action="store_true",
                   help="不复制连接资产（目标环境已有连接时用）")
    p.set_defaults(func=cmd_clone)

    p = sub.add_parser("import", help="upload a generated jar into a running BI server")
    p.add_argument("jar")
    p.add_argument("--server", default="http://127.0.0.1:8090")
    p.add_argument("--user", default="admin")
    p.add_argument("--password", default="g5")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--desktop-account", default=None,
                   help="desktop (club) account, used when the server asks for a desktop login")
    p.add_argument("--desktop-password", default=None)
    p.set_defaults(func=cmd_import)

    def add_workspace(name, help_text, dir_name, builder):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("page_dir", help="页面目录（其下会建 %s/）" % dir_name)
        p.add_argument("--title", help="页面标题（默认取目录名）")
        p.add_argument("--page-name", help="BI 里显示的页面名（默认同 title）")
        p.add_argument("--table", help="目标表名（写进 README 与 spec 骨架）")
        p.add_argument("--purpose", help="一句话业务目的（写进 README）")
        p.add_argument("--from", dest="from_spec",
                       help="复制一份已有 spec 作为起点，如 examples/型砂分析-筛选.json")
        p.add_argument("--force", action="store_true", help="覆盖已存在的 README/spec/build.sh")
        p.add_argument("--status", action="store_true", help="只体检：文件是否齐、jar 是否比 spec 旧")
        p.add_argument("--dir-name", default=dir_name,
                       help="工作区目录名（默认 %s）" % dir_name)
        p.add_argument("--builder", choices=("build", "build11"), default=builder,
                       help="build=10.2 模板 jar；build11=11.0 资源部署包")
        p.add_argument("--board", default="", help="指标所属板块（默认目录 外部导入/<本地|工厂>/<board>/<指标>_<日期>）")
        p.add_argument("--indicator", default="", help="指标名称（默认目录 外部导入/<本地|工厂>/<板块>/<indicator>_<日期>）")
        p.set_defaults(func=cmd_workspace)

    add_workspace("workspace", "init/inspect the per-page workdir (spec, jar, context)",
                  "yonghong", "build")
    add_workspace("workspace11", "init/inspect an 11.0 resource-deployment workdir (YONGHONG-BI)",
                  "YONGHONG-BI", "build11")

    args = parser.parse_args(argv)
    return args.func(args)


EXAMPLE = {
    "name": "发动机节拍看板",
    "size": [1000, 700],
    "user": "admin",
    "data": {
        "name": "发动机节拍",
        "columns": [
            {"name": "station_name", "label": "工位", "type": "string", "dim": True},
            {"name": "shift", "label": "班次", "type": "string", "dim": True},
            {"name": "cycle_time_s", "label": "节拍(秒)", "type": "number", "dim": False},
        ],
        "rows": [
            ["OP10", "白班", 41.4],
            ["OP20", "白班", 52.9],
            ["OP30", "夜班", 47.2],
        ],
    },
    "elements": [
        {"kind": "text", "name": "标题", "pos": [40, 20], "size": [600, 40], "text": "发动机节拍看板"},
        {"kind": "chart", "chart": "bar", "name": "图表1", "pos": [40, 80], "size": [600, 300],
         "x": ["station_name"], "y": [{"col": "cycle_time_s", "agg": "avg", "label": "平均节拍"}],
         "title": "各工位平均节拍"},
        {"kind": "table", "name": "表格1", "pos": [40, 400], "size": [600, 240],
         "cols": ["station_name", "shift", "cycle_time_s"], "title": "明细"},
    ],
}


if __name__ == "__main__":
    sys.exit(main())
