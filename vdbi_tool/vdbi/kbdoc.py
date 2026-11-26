"""Turn ``kb/fields.json`` into the Markdown knowledge base under ``kb/``.

The narrative parts encode what was reversed from ``product.jar`` (constants,
serialization rules, how the renderer casts option classes).  The tables are
generated from the shipped pages so they stay true to *this* build.
"""

from __future__ import annotations

import json
import os

# ---------------------------------------------------------------- constants
#: chart type -> human name.  Values come from ``g5/chart/CConstants.class``.
MTYPES = {
    1: "柱状图", 257: "3D 柱状图", 513: "分组/堆叠柱", 769: "3D 堆叠柱",
    1537: "堆叠柱(不重置)", 1793: "3D 堆叠柱(不重置)",
    2: "折线图", 514: "堆叠折线", 1538: "堆叠折线(不重置)",
    8: "面积图", 520: "堆叠面积", 1544: "堆叠面积(不重置)",
    528: "饼图", 784: "3D 饼图", 544: "环形图", 531: "玫瑰图",
    4: "文本/提示", 5: "帕累托图", 6: "地图", 7: "气泡图", 9: "词云",
    11: "树结构", 12: "矩形树图", 13: "箱线图", 14: "热力图", 16: "KPI 卡片",
    17: "多系列直方图", 18: "甘特图", 64: "雷达图", 128: "填充雷达图",
    515: "瀑布图", 540: "散点/点图",
}

#: mark option class each ``mtype`` expects (renderer casts ``SingleMarkCol.mopt``).
MOPT = {
    1: "StackMarkOpt", 257: "StackMarkOpt", 513: "StackMarkOpt", 769: "StackMarkOpt",
    1537: "StackMarkOpt", 1793: "StackMarkOpt",
    2: "LineMarkOpt", 514: "LineMarkOpt", 1538: "LineMarkOpt",
    8: "LineMarkOpt", 520: "LineMarkOpt", 1544: "LineMarkOpt",
    528: "PieMarkOpt", 784: "PieMarkOpt", 544: "DonutMarkOpt", 531: "PieMarkOpt",
}

AGG = {
    "SumTotal": 30, "CountTotal": 53, "AvgTotal": 59, "DCountTotal": 60,
    "MaxTotal": 61, "MinTotal": 62, "NoneTotal": 64, "MedianTotal": 67,
    "ModeTotal": 68, "PopulationStdDeviationTotal": 69, "CountAllTotal": 720,
}

ELEMENT_INDEX = {
    "TextElem": 200, "PivotElem": 201, "TableElem": 202, "FilterListElem": 204,
    "CalendarElem": 205, "RangeElem": 206, "GaugeElem": 207, "ChartElem": 208,
    "ImageElem": 209, "TextParamElem": 210, "ComboParamElem": 213, "TabElem": 214,
    "ExplodedElem": 215, "FormTableElem": 216, "ListParamElem": 222,
    "FilterTreeElem": 223, "CommitElem": 224, "GroupContainerElem": 225,
    "CustomizedElem": 228, "CarouselElem": 229, "UploaderElem": 243,
    "RangeParamElem": 244, "TreeParamElem": 245, "FilterPopupElem": 248,
    "CardGroupElem": 250, "FilterTreeLabelElem": 256, "ReticulationElem": 2295,
}


def _table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join([" --- "] * len(header)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(out)


def _fmt_examples(values):
    if not values:
        return ""
    text = ", ".join(v.replace("|", "\\|") for v in values[:2])
    return text if len(text) <= 70 else text[:67] + "…"


def _types(counter):
    return "/".join(sorted(counter, key=lambda k: -counter[k]))


def write_page_skeleton(fields, out):
    page = fields["page"]
    rows = []
    for key, count in sorted(page["keys"].get("page", {}).items(), key=lambda kv: -kv[1]):
        vals = list(page["values"].get("page", {}).get(key, {}))
        rows.append((key, count, _fmt_examples(vals)))
    text = f"""# 01 页面骨架

一个页面 = `g5.db.Dashboard`(index 199) 的一棵 Info 树，落盘为 zip 里的一个条目（裸流，带类索引）。
94 个自带页面里，顶层键的出现次数如下——**出现次数 = 稀有度**，`ver/pcViewShow/mobileViewShow/props`
几乎必然存在，其余是可选配置。

{_table(rows, ["键", "出现页数", "典型值"])}

## 常用配置块

- `props` (`AssetProps` 787)：`creator / modifier / createTS / modifyTS / id`，导入时服务端会重写 id。
- `page` (`PageSetting`)：
{_table([(k, c, _fmt_examples(list(page["values"].get("page", {}).get(k, {}))))
         for k, c in sorted(page["keys"].get("page", {}).items(), key=lambda kv: -kv[1])],
        ["PageSetting 键", "出现页数", "典型值"])}

- `gridLayout` (`DBGridLayout`)：栅格布局（`names/sizes/poss/elems/cellPadding`）。自由布局的页面
  可以不写；`elems` 里的几何用 `model.pos`/`model.size`（像素）即可。
- `usize`：画布尺寸（`Dimension`）。
- `themeId`：产品自带主题 id，例 `SYSTEM_CLASSIC_BLUE`；`uniqueTheme.ref` 指向 `system/Classic Blue`。
- `elems`：`map16`，键是元素名（页面上显示的名字），值是元素对象（`g5.db.elem.*`）。
"""
    open(os.path.join(out, "01-页面骨架.md"), "w", encoding="utf-8").write(text)


def write_elements(fields, out):
    elems = fields["elements"]
    rows = []
    for name, info in sorted(elems.items(), key=lambda kv: -kv[1]["count"]):
        short = name.split(".")[-1]
        model = ""
        for key in info["keys"]:
            if key["name"] == "model" and "info" in key["types"]:
                model = "model"
        rows.append((short, info["index"], info["count"], model or "-"))
    body = [f"# 02 元素类型\n",
            f"自带语料里出现的元素类共 {len(elems)} 种。元素 = `{{model, id}}`，`model` 里才是几何与业务字段。\n",
            _table(rows, ["元素类", "index", "出现次数", "备注"]), ""]
    for name, info in sorted(elems.items(), key=lambda kv: -kv[1]["count"])[:12]:
        short = name.split(".")[-1]
        body.append(f"\n## {short}（index {info['index']}，{info['count']} 个）\n")
        rows = [(k["name"], k["count"], _types(k["types"]), _fmt_examples(k["examples"]))
                for k in info["keys"][:24]]
        body.append(_table(rows, ["model 字段", "出现次数", "类型", "示例"]))
    open(os.path.join(out, "02-元素类型.md"), "w", encoding="utf-8").write("\n".join(body))


def write_charts(fields, out):
    charts = fields["charts"]
    rows = []
    for mtype, info in charts.items():
        mt = int(mtype) if str(mtype).lstrip("-").isdigit() else None
        rows.append((mtype, MTYPES.get(mt, "?"), info["count"],
                     _types(info["xcols"]) or "-", _types(info["ycols"]) or "-",
                     _types(info["mopt"]) or "-", ", ".join(info["templates"][:2])))
    const = [(k, MTYPES[k], "", MOPT.get(k, "")) for k in sorted(MTYPES)]
    text = f"""# 03 图表

## 3.1 图表类型 = `ChartQInfo.mtype`

图表类型不是存在 `ChartInfo` 里，而是 `qinfos[0].mtype` 一个 short；每个 `ycols` 里的
`SingleMarkCol.mtype` 也要同步改。常量来自 `g5/chart/CConstants.class`：

{_table(const, ["mtype", "常量", "含义", "要求的 mopt 类"])}

## 3.2 自带语料里的实际用法

{_table(rows, ["mtype", "含义", "出现", "xcols 类", "ycols 类", "mopt 类", "模板"])}

要点：

- `xcols` 放维度（`ChartDimCol`），`ycols` 放度量（`SingleMarkCol`），但**分组饼图**把切片维度
  放在 `ycols[0]`、度量放 `ycols[1]`（见 `__Light_Group Pie Chart__`）。
- 一个 `ycols` 里可以混多种 `mtype`（柱+线组合图）；每个 mark 的 `mopt` 必须与它自己的
  `mtype` 匹配，否则渲染期 `ClassCastException`（错误码 110099999）。
- 列名就是普通列名（`总成本`），聚合由 `subcol.total` 的空 Info 节点类决定：
  {", ".join(f"`{k}`={v}" for k, v in AGG.items())}。
- 标题在 `model/cinfo/xtitle/title`（`ChartTitleOpt`），不是 `model.title`。
- 模板自带的 `model.script` 里常写着别的元素名（`图表39.axisrange.size=20;`），生成新图时要清空。
- `blend` 只接受 1/2/4；写 0 会报 `发现不支持的类型: "0"`。

## 3.3 组件模板库

组件在 `bihome/dashboard/__component__/<名>__<时间戳><随机>/<名>.db`，一个模板一个元素，
直接深拷贝即可（`vdbi.build.load_element()`）。
"""
    open(os.path.join(out, "03-图表.md"), "w", encoding="utf-8").write(text)


def write_tables(fields, out):
    elems = fields["elements"]
    chunks = ["# 04 表格 / 交叉表 / 指标卡\n"]
    for name in ("g5.db.elem.TableElem", "g5.db.elem.PivotElem", "g5.db.elem.GaugeElem",
                 "g5.db.elem.TextElem"):
        info = elems.get(name)
        if not info:
            continue
        short = name.split(".")[-1]
        chunks.append(f"\n## {short}（index {info['index']}，{info['count']} 个）\n")
        model_keys = None
        rows = []
        for key in info["keys"][:12]:
            rows.append((key["name"], key["count"], _types(key["types"]), _fmt_examples(key["examples"])))
        chunks.append(_table(rows, ["字段", "出现次数", "类型", "示例"]))
    chunks.append("""
## 绑定结构

- 普通表格 `TableElem.model`：`qinfos[0]` = `g5.db.model.DBQInfo { src, cols[], aggregate }`，
  每个 `col` 是 `#11 { gspan, col:#8, sinfo:#63 }` 包装。
- 交叉表 `PivotElem.model.qinfos[0]`（`#15`）通过 `rgrps/cgrps/measures` 绑定行分组、列分组和度量。见[本机和工厂样本](11-报表功能研究.md#明细表与原生交叉表)。
- 指标卡 `GaugeElem.model.qinfos[0]`（`#191`）通过 `col` 和可选的 `targetCol` 绑定指标与目标，`model.data` 保存数值文本。见[仪表、数字格式与百分比](13-钻取排名与指标显示.md#仪表数字格式与百分比)。
- 所有表格样式来自 `styleId`（例 `SYSTEM_MOON_LIGHT_@LIGHT_HEADER_BORDERS_BANDS`），
  自带 `TableStyle-17920-*` 资产。
""")
    open(os.path.join(out, "04-表格与交叉表.md"), "w", encoding="utf-8").write("\n".join(chunks))


def write_containers(fields, out):
    text = f"""# 05 容器、分页签与联动

## 5.1 分页签 `TabElem`（index 214）

```
TabModel {{
  subs   : ["group1", "group2"]     # 每个页签挂一个容器元素（也可以是单个图表）
  alias  : ["电控一线", "电控二、三线"]
  dir    : 0 | 5 | 6 | 1 | 2 | 3 | 4 # 顶部左/右/居中、底部、左侧、右侧、隐藏
  sidx                               # 保存的页签索引，从 0 起
  labelWidth/labelHeight/labelGap
  carousel / carInterval             # 自动轮播
  layout(autoLayout = {{
    sizeType, size, pos, labelGap, fmap, defaultSize, etype, labelWidth, dir, labelHeight }})
}}
```

## 5.2 容器 `GroupContainerElem`（index 225）

```
GroupContainerModel {{
  subs : ["gauge3", "text2", ...]    # 子元素名
  pos/size/layout/depth
}}
```

**页签内部要放多个元素时，用一个 GroupContainer 装它们，再把容器名写进 `TabModel.subs`。**
元素仍然是页面 `elems` 里的普通成员，只是被容器「引用」，所以几何坐标是页面绝对坐标。

默认签、公共标题和多查询绑定见[页签实验](11-报表功能研究.md#页签与多查询)。

## 5.3 其它容器

- `CardGroupElem`（250）：卡片组。
- `CarouselElem`（229）：轮播。
- `CustomizedElem`（228）：自定义（HTML/JS）。
- `ReticulationElem`（2295）：网格/装饰。
"""
    open(os.path.join(out, "05-容器与分页签.md"), "w", encoding="utf-8").write(text)


def write_filters(fields, out):
    elems = fields["elements"]
    rows = []
    for name, info in elems.items():
        short = name.split(".")[-1]
        if short in ("FilterListElem", "CalendarElem", "RangeElem", "TextParamElem",
                     "ListParamElem", "ComboParamElem", "CommitElem", "FilterTreeElem",
                     "TreeParamElem", "RangeParamElem", "FilterPopupElem"):
            rows.append((short, info["index"], info["count"],
                         ", ".join(k["name"] for k in info["keys"][:8])))
    text = f"""# 06 过滤与参数

{_table(rows, ["元素", "index", "出现", "主要字段"])}

## 约定

- 过滤器/参数元素都通过 `model.fqinfo`（`g5.db.model.DBQInfo` 变体）绑定查询的列；
  过滤器还会写 `model.filterMap0`（目标元素 → 受影响的列）。
- `CommitElem`（提交按钮）把参数一次性推给查询（`commitType`、`filterMap0` 在
  `g5.db.elem.CommitElem.model` 里）。
- 参数的取值集合存在 `model.items`/`model.data`，默认值在 `model.def`。
- 页面级开关：`filterArea`（是否显示过滤区）、`filterAreaSize`、`filterAreaFold`、
  `filterAreaShowSep`、`paramElemTransNull`（参数为空时是否传 null）。
"""
    open(os.path.join(out, "06-过滤与参数.md"), "w", encoding="utf-8").write(text)


def write_fields(fields, out):
    lines = ["# 07 字段参考（由自带语料自动生成）\n",
             "每个 `g5.*` 类在 94 个页面 + 209 个组件里实际出现过的字段、类型、次数与示例。",
             "「次数」相对于该类被观察到的实例数——低于实例数说明是可选字段（也受 STORE hints 省零影响）。\n"]
    for name, info in sorted(fields["classes"].items(), key=lambda kv: -kv[1]["count"]):
        flds = fields["fields"].get(name)
        if not flds:
            continue
        lines.append(f"\n## {name}（index {info['index']}，{info['count']} 个实例）\n")
        rows = [(k, v["count"], _types(v["types"]), _fmt_examples(v["examples"]))
                for k, v in list(flds.items())[:30]]
        lines.append(_table(rows, ["字段", "出现", "类型", "示例"]))
    open(os.path.join(out, "07-字段参考.md"), "w", encoding="utf-8").write("\n".join(lines))


def build(kb_dir: str):
    with open(os.path.join(kb_dir, "fields.json"), encoding="utf-8") as handle:
        fields = json.load(handle)
    write_page_skeleton(fields, kb_dir)
    write_elements(fields, kb_dir)
    write_charts(fields, kb_dir)
    write_tables(fields, kb_dir)
    write_containers(fields, kb_dir)
    write_filters(fields, kb_dir)
    write_fields(fields, kb_dir)
    return fields


if __name__ == "__main__":
    base = os.path.join(os.path.dirname(__file__), "..", "..", "kb")
    build(os.path.abspath(base))
    print("docs written to", os.path.abspath(base))
