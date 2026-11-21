"""Read/inspect vividime artifacts: template jars, dashboard ``.db``, ``.sqry``, ``.conn``."""
from __future__ import annotations

import zipfile
import zlib

from . import g5io as G


def load_any(path: str):
    """Return ``(kind, entries)`` for a jar / zlib-wrapped asset / raw stream."""
    raw = open(path, "rb").read()
    if raw[:2] == b"PK":
        return "jar", read_jar(raw)
    try:
        payload = zlib.decompress(raw)
        return "asset", G.parse_data(payload)
    except zlib.error:
        return "stream", G.parse(raw)


def read_jar(raw: bytes):
    zf = zipfile.ZipFile(__import__("io").BytesIO(raw))
    return {"entries": {n: zf.read(n) for n in zf.namelist()}, "order": zf.namelist()}


def dump(node, indent=0, max_depth=8):
    """Yield readable lines for an AST node."""
    pad = "  " * indent
    if node[0] == "info":
        yield "%s<%s>" % (pad, G.cname(node[1]) or ("#%d" % node[1]))
        if indent // 2 >= max_depth:
            return
        for key, value in node[2]:
            if value[0] in ("info", "arr", "map16", "map22"):
                if value[0] == "info":
                    yield "%s%s:" % (pad, key)
                    for line in dump(value, indent + 1, max_depth):
                        yield line
                elif value[0] == "arr":
                    yield "%s%s: [%d]" % (pad, key, len(value[1]))
                    for i, item in enumerate(value[1][:8]):
                        for line in dump(item, indent + 2, max_depth):
                            yield line
                else:
                    items = G.map_dict(value)
                    yield "%s%s: {%d}" % (pad, key, len(items) if items is not None else len(value[1]))
            else:
                yield "%s%s = %r" % (pad, key, G.val(value))
    elif node[0] == "arr":
        yield "%s[%d]" % (pad, len(node[1]))
        for i, item in enumerate(node[1][:8]):
            for line in dump(item, indent + 1, max_depth):
                yield line
    else:
        yield "%s%r" % (pad, G.val(node))


def _try_parse(body: bytes):
    """Parse ``body`` with the current profile, retrying as 11.x on failure."""
    try:
        return G.parse(body), None
    except Exception as first:                      # noqa: BLE001 - fall back to 11.0
        G.set_version_profile("11.0")
        try:
            return G.parse(body), "11.0"
        except Exception:                           # noqa: BLE001 - keep the first error
            G.set_version_profile("10.2")
            raise first


def describe(path: str) -> str:
    kind, data = load_any(path)
    lines = ["file: %s" % path, "kind: %s" % kind]
    if kind == "jar":
        for name in data["order"]:
            body = data["entries"][name]
            lines.append("  entry %-72s %8d B" % (name, len(body)))
            if name == "metaInfo":
                node, prof = _try_parse(body)
                if prof:
                    lines.append("    wire profile: %s" % prof)
                lines.extend("    " + l for l in dump(node, max_depth=4))
            elif not name.startswith("template_path/"):
                node, prof = _try_parse(body)
                lines.extend("    " + l for l in dump(node, max_depth=2))
    else:
        lines.extend(dump(G.INFO(0, data) if kind == "asset" else data, max_depth=6))
    return "\n".join(lines)
