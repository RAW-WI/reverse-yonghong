#!/usr/bin/env python3
"""生成一份最小可用的 vividime report spec。

用法（在仓库根目录）：
    python3 .claude/skills/vividime-report/scripts/scaffold_spec.py \
        --name 电压趋势 --table vividime.ads_qos_voltage \
        --x ts --y voltage --out examples/电压趋势.json

生成的 spec 之后仍需人工/AI 补：SQL 别名、columns、元素 pos/size、筛选与图表类型。
只做骨架，不替代 references/spec.md。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

CONNECTION = "___CONNECTION___/vividime/dataphin湖仓结果数据"
CONNECTION_ID = "3113cc87-00f7-4334-9ec3-cb6e70252ec1"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="页面名（同时是 jar 内页面名）")
    ap.add_argument("--table", required=True, help="库.表 或 SQL 子查询")
    ap.add_argument("--x", default="", help="x 轴列（图表用）")
    ap.add_argument("--y", default="", help="y 轴列（图表用，多个用逗号分隔）")
    ap.add_argument("--kind", default="table", choices=["table", "chart"])
    ap.add_argument("--chart", default="line", choices=["line", "bar", "stack_bar", "area", "pie"])
    ap.add_argument("--out", required=True, help="输出 spec 路径")
    args = ap.parse_args()

    ys = [c.strip() for c in args.y.split(",") if c.strip()]
    x = args.x.strip()
    select_cols = ([x] if x else []) + ys
    if not select_cols:
        ap.error("至少给 --x 或 --y")

    # 骨架 SQL：显式列 + 中文别名，避免 select *
    sql = "select " + ", ".join(f"`{c}` as `{c}`" for c in select_cols) + f" from {args.table}"
    columns = [{"name": x, "logical": "string"}] if x else []
    columns += [{"name": c, "logical": "number"} for c in ys]

    elements: list[dict] = [
        {"kind": "text", "name": "标题", "text": args.name, "pos": [16, 10], "size": [600, 30], "font_size": 18}
    ]
    if args.kind == "table":
        elements.append(
            {
                "kind": "table",
                "name": "明细表",
                "pos": [16, 60],
                "size": [1888, 700],
                "columns": [{"col": c} for c in select_cols],
            }
        )
    else:
        elements.append(
            {
                "kind": "chart",
                "chart": args.chart,
                "name": "图表",
                "title": args.name,
                "pos": [16, 60],
                "size": [1888, 700],
                "x": [x] if x else [],
                "y": [{"col": c, "color": "#2E86DE" if i == 0 else "#E74C3C"} for i, c in enumerate(ys)],
            }
        )

    spec = {
        "name": args.name,
        "size": [1920, 1080],
        "user": "admin",
        "theme": "SYSTEM_CLASSIC_BLUE",
        "filter_bar": False,
        "data": {
            "mode": "live",
            "name": f"{args.name}查询",
            "folder": "质量数据",
            "connection": CONNECTION,
            "connectionId": CONNECTION_ID,
            "sql": sql,
            "columns": columns,
        },
        "elements": elements,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    abs_out = out.resolve()
    print(f"wrote {abs_out}")
    print(
        "next: cd vdbi_tool && python3 -m vdbi.cli build "
        f"{abs_out} -o {abs_out.with_suffix('.jar')}"
    )


if __name__ == "__main__":
    main()
