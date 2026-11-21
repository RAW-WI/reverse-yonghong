"""Mine the product's own pages/components into a field-level knowledge base.

Everything the generator knows about "what a field means" either comes from
reversed source code (see docs/逆向报告.md) or from observing the shipped
examples.  This module does the observation part: it walks every ``.db`` under
``bihome/dashboard`` (94 demo pages + 209 component templates), flattens each
element/model subtree, and aggregates

* which keys each ``g5`` class actually carries,
* their serialized types,
* how often they appear (so "always present" vs "optional"),
* a few representative values.

The result is ``kb/fields.json`` (machine readable) which the docs generator
turns into ``kb/07-字段参考.md``.
"""

from __future__ import annotations

import glob
import json
import os
from collections import Counter, defaultdict

from . import g5io as G

HOME = "/Applications/vividimeBI/vividime/bihome/dashboard"


def _pages():
    for path in sorted(glob.glob(os.path.join(HOME, "*", "*.db"))):
        yield ("page", path)
    for path in sorted(glob.glob(os.path.join(HOME, "__component__", "*", "*.db"))):
        yield ("component", path)


def _short(value, limit: int = 60):
    text = repr(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


class Stats:
    def __init__(self):
        # class name -> key -> counters
        self.keys = defaultdict(Counter)
        self.types = defaultdict(lambda: defaultdict(Counter))
        self.samples = defaultdict(lambda: defaultdict(list))
        self.class_count = Counter()
        self.class_index = {}
        self.parents = defaultdict(Counter)   # class -> parent key path

    def feed(self, node, path=""):
        if not isinstance(node, tuple) or not node:
            return
        if node[0] == "info":
            name = G.cname(node[1])
            self.class_count[name] += 1
            self.class_index[name] = node[1]
            for key, value in G.entries(node):
                self.keys[name][key] += 1
                self.types[name][key][value[0]] += 1
                if len(self.samples[name][key]) < 3 and value[0] not in ("info", "arr", "map16", "map22"):
                    sample = _short(G.val(value))
                    if sample not in self.samples[name][key]:
                        self.samples[name][key].append(sample)
                if path:
                    self.parents[name][path] += 1
                self.feed(value, key)
        elif node[0] in ("arr", "map16", "map22"):
            for item in node[1]:
                child = item[1] if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) else item
                self.feed(child, path + "[]")


def collect(stats: Stats | None = None) -> Stats:
    stats = stats or Stats()
    for kind, path in _pages():
        try:
            root = G.INFO(0, G.decode_db(open(path, "rb").read()))
        except Exception:
            continue
        stats.feed(root)
    return stats


def element_inventory(stats: Stats) -> dict:
    """Element class -> {count, model class, key stats}."""
    out = {}
    for name, count in stats.class_count.items():
        if not name.startswith("g5.db.elem."):
            continue
        out[name] = {
            "index": stats.class_index.get(name),
            "count": count,
            "keys": [
                {
                    "name": key,
                    "count": stats.keys[name][key],
                    "types": dict(stats.types[name][key]),
                    "examples": stats.samples[name][key],
                }
                for key in sorted(stats.keys[name], key=lambda k: -stats.keys[name][k])
            ],
        }
    return out


def chart_inventory() -> dict:
    """mtype -> {count, element names, slot classes, mopt classes}."""
    out = defaultdict(lambda: {"count": 0, "templates": [], "xcols": Counter(), "ycols": Counter(),
                               "mopt": Counter(), "blend": Counter()})
    for kind, path in _pages():
        try:
            root = G.INFO(0, G.decode_db(open(path, "rb").read()))
        except Exception:
            continue
        elems = G.map_dict(G.get(root, "elems")) or {}
        for name, element in elems.items():
            if element[0] != "info" or element[1] != 208:
                continue
            qinfos = G.get(G.get(element, "model"), "qinfos")
            if not qinfos or not qinfos[1]:
                continue
            qi = qinfos[1][0]
            mtype = G.val(G.get(qi, "mtype"))
            bucket = out[mtype]
            bucket["count"] += 1
            if kind == "component":
                bucket["templates"].append(os.path.basename(os.path.dirname(path)))
            for x in (G.get(qi, "xcols")[1] if G.get(qi, "xcols") else []):
                bucket["xcols"][G.cls_of(x).split(".")[-1]] += 1
            for y in (G.get(qi, "ycols")[1] if G.get(qi, "ycols") else []):
                bucket["ycols"][G.cls_of(y).split(".")[-1]] += 1
                mopt = G.get(y, "mopt")
                if mopt is not None:
                    bucket["mopt"][G.cls_of(mopt).split(".")[-1]] += 1
            blend = G.get(qi, "blend")
            if blend is not None:
                bucket["blend"][G.val(blend)] += 1
    return {
        str(mtype): {
            "count": bucket["count"],
            "templates": bucket["templates"][:6],
            "xcols": dict(bucket["xcols"]),
            "ycols": dict(bucket["ycols"]),
            "mopt": dict(bucket["mopt"]),
            "blend": {str(k): v for k, v in bucket["blend"].items()},
        }
        for mtype, bucket in sorted(out.items(), key=lambda kv: -kv[1]["count"])
    }


def page_inventory() -> dict:
    """Page-level knobs observed across the demo pages."""
    pages = 0
    keys = defaultdict(Counter)
    values = defaultdict(lambda: defaultdict(Counter))
    for kind, path in _pages():
        if kind != "page":
            continue
        try:
            root = G.INFO(0, G.decode_db(open(path, "rb").read()))
        except Exception:
            continue
        pages += 1
        for key, value in G.entries(root):
            keys["page"][key] += 1
            if value[0] not in ("info", "arr", "map16", "map22"):
                values["page"][key][_short(G.val(value))] += 1
        for knob in ("page", "demoOpt"):
            node = G.get(root, knob)
            if node is None or node[0] != "info":
                continue
            for key, value in G.entries(node):
                keys[knob][key] += 1
                if value[0] not in ("info", "arr", "map16", "map22"):
                    values[knob][key][_short(G.val(value))] += 1
        grid = G.get(root, "gridLayout")
        if grid is not None:
            for key, value in G.entries(grid):
                keys["gridLayout"][key] += 1
    return {
        "pages": pages,
        "keys": {scope: dict(counter) for scope, counter in keys.items()},
        "values": {scope: {k: dict(v) for k, v in mapping.items()} for scope, mapping in values.items()},
    }


def build(out_dir: str = "kb") -> dict:
    stats = collect()
    data = {
        "classes": {name: {"index": stats.class_index[name], "count": count}
                     for name, count in stats.class_count.most_common()},
        "elements": element_inventory(stats),
        "charts": chart_inventory(),
        "page": page_inventory(),
    }
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "fields.json"), "w", encoding="utf-8") as handle:
        json.dump({
            "classes": data["classes"],
            "elements": data["elements"],
            "charts": data["charts"],
            "page": data["page"],
            "fields": {
                name: {
                    key: {
                        "count": stats.keys[name][key],
                        "types": dict(stats.types[name][key]),
                        "examples": stats.samples[name][key],
                    }
                    for key in sorted(stats.keys[name], key=lambda k: -stats.keys[name][k])
                }
                for name in stats.class_count
            },
        }, handle, ensure_ascii=False, indent=1)
    return data


if __name__ == "__main__":
    summary = build(os.path.join(os.path.dirname(__file__), "..", "..", "kb"))
    print("classes", len(summary["classes"]))
    print("elements", len(summary["elements"]))
    print("chart types", len(summary["charts"]))
    print("pages", summary["page"]["pages"])
