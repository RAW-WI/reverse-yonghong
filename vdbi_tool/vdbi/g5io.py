"""g5 asset binary codec (vividime / 永洪 BI 10.2).

Reverse engineered from product.jar (g5.io.*, g5.Info, g5.BInfo) and verified by
byte-identical round trips of real artifacts (page body, metaInfo, .db, .sqry, .conn).

Wire format (all big endian, DataOutputStream semantics)
--------------------------------------------------------
data  := entry* short(-3)                       # "writeData" payload (.db/.sqry/.conn)
page  := short(classIndex) entry* short(-3)     # jar entry, raw (not compressed)
entry := value UTF(key)                         # value FIRST, then the key
value := short(tag) payload
    tag > 0   nested Info of that class index, followed by entry* short(-3)
    -2        null (no payload)
    -4        int(n) then n values, each value starts with its own tag
    -5        byte  boolean
    -6        byte
    -7        short
    -8        int
    -9        long
    -10       float
    -11       double
    -12       UTF string
    -13       int x, int y                       (java.awt.Point)
    -14       int w, int h                       (java.awt.Dimension)
    -15       UTF name, short style, short size, byte underline, byte strike
    -16       map  (an Info whose class writes entries; standard form = "_M^K_"/"_M^V_")
    -17       short x, y, w, h                   (RectangleS)
    -18       UTF decimal                        (BigDecimal)
    -21       long millis                        (Timestamp)
    -22       linked map (same wire shape as -16)
    670/681   AssetRef, custom payload (see below); index differs per release

UTF: 2-byte big-endian byte length + modified UTF-8. Strings of 21000+ chars are
split into 21000-char chunks; every chunk except the last gets the marker
"_YH__10_0__LS_" appended (DataOutputStream2.LONG_STR_MARK).

AssetRef (g5.common.rep.AssetRef overrides writeData):
    short type, UTF path, byte(assetId == null) [UTF assetId],
    byte(desc == null) [UTF desc]        # hints == STORE (2); other hints add fields

    The class index is 670 on 10.x and 681 on 11.x.  11.x also appends two opaque
    bytes after the assetId/desc block (``00 01`` in every observed 11.0 export);
    they are preserved verbatim in ``["tail"]`` so round trips stay byte-exact.
    ``parse`` detects the profile from the leading ``ver`` entry, so callers do
    not need to know which release produced a jar.

AST nodes (plain tuples, cheap to build/modify):
    ('info', index, [(key, node), ...])
    ('arr', [node, ...])
    ('map16'|'map22', [(key, node), ...])   ordered; standard maps are zip-able
    ('str'|'bool'|'byte'|'short'|'int'|'long'|'float'|'double', value)
    ('null',)
    ('pt', x, y) ('dim', w, h) ('rect', x, y, w, h)
    ('font', name, style, size, underline, strike)
    ('big', decimal_str) ('ts', millis) ('assetref', {...})
"""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

MARK = "_YH__10_0__LS_"
STR_CHUNK = 21000

_here = Path(__file__).resolve().parent
with open(_here / "index_data.json", "r", encoding="utf-8") as _f:
    IDX = {int(k): v for k, v in json.load(_f)["map"].items()}

CLS2IDX = {}
for _i, _n in IDX.items():
    CLS2IDX.setdefault(_n, _i)

# a handful of class indices that getIndex() computes instead of returning a constant
KNOWN = {
    102: "g5.db.model.TableModel",
    104: "g5.db.model.FilterListModel",
    105: "g5.db.model.CalendarModel",
    108: "g5.db.model.ChartModel",
    115: "g5.db.model.CommitModel",
    14: "g5.db.model.DBQInfo",
    47: "g5.db.ConnInfo",
}
for _i, _n in KNOWN.items():
    IDX.setdefault(_i, _n)


def cname(idx: int) -> str:
    return IDX.get(idx, "#%d" % idx)


# --------------------------------------------------------------------------- reader
class Reader:
    __slots__ = ("d", "p")

    def __init__(self, data: bytes, pos: int = 0):
        self.d = data
        self.p = pos

    def u1(self) -> int:
        v = self.d[self.p]
        self.p += 1
        return v

    def raw(self, n: int) -> bytes:
        v = self.d[self.p:self.p + n]
        self.p += n
        return v

    def i1(self) -> int:
        v = struct.unpack_from(">b", self.d, self.p)[0]
        self.p += 1
        return v

    def i2(self) -> int:
        v = struct.unpack_from(">h", self.d, self.p)[0]
        self.p += 2
        return v

    def i4(self) -> int:
        v = struct.unpack_from(">i", self.d, self.p)[0]
        self.p += 4
        return v

    def i8(self) -> int:
        v = struct.unpack_from(">q", self.d, self.p)[0]
        self.p += 8
        return v

    def f4(self) -> float:
        v = struct.unpack_from(">f", self.d, self.p)[0]
        self.p += 4
        return v

    def f8(self) -> float:
        v = struct.unpack_from(">d", self.d, self.p)[0]
        self.p += 8
        return v

    def utf1(self) -> str:
        n = struct.unpack_from(">H", self.d, self.p)[0]
        self.p += 2
        b = self.d[self.p:self.p + n]
        self.p += n
        out = []
        i = 0
        while i < n:
            c = b[i]
            if c < 0x80:
                out.append(chr(c))
                i += 1
            elif (c >> 5) == 0x6 and i + 1 < n:
                out.append(chr(((c & 0x1F) << 6) | (b[i + 1] & 0x3F)))
                i += 2
            elif (c >> 4) == 0xE and i + 2 < n:
                out.append(chr(((c & 0xF) << 12) | ((b[i + 1] & 0x3F) << 6) | (b[i + 2] & 0x3F)))
                i += 3
            else:
                out.append("\ufffd")
                i += 1
        return "".join(out)

    def utf(self) -> str:
        s = self.utf1()
        while s.endswith(MARK):
            s = s[:-len(MARK)] + self.utf1()
        return s


class WireProfile:
    """AssetRef encoding used by one product release.

    Only the AssetRef class index and its trailing byte count differ between the
    releases we have seen; every other tag is identical.
    """

    __slots__ = ("ver", "assetref_idx", "assetref_tail")

    def __init__(self, ver: str, assetref_idx: int, assetref_tail: int):
        self.ver = ver
        self.assetref_idx = int(assetref_idx)
        self.assetref_tail = int(assetref_tail)

    def __repr__(self) -> str:
        return "WireProfile(%r, %d, %d)" % (self.ver, self.assetref_idx, self.assetref_tail)

    def __eq__(self, other) -> bool:
        return (isinstance(other, WireProfile)
                and (self.ver, self.assetref_idx, self.assetref_tail)
                == (other.ver, other.assetref_idx, other.assetref_tail))

    def __hash__(self) -> int:
        return hash((self.ver, self.assetref_idx, self.assetref_tail))


WIRE_10 = WireProfile("10.2", 670, 0)
WIRE_11 = WireProfile("11.0", 681, 2)


def wire_for_version(ver: str) -> WireProfile:
    """Profile for a product version string ("11.0.6b" -> WIRE_11)."""
    return WIRE_11 if (ver or "").strip().startswith("11") else WIRE_10


def _current_wire() -> WireProfile:
    if (ASSETREF_IDX, ASSETREF_TAIL) == (WIRE_10.assetref_idx, WIRE_10.assetref_tail):
        return WIRE_10
    if (ASSETREF_IDX, ASSETREF_TAIL) == (WIRE_11.assetref_idx, WIRE_11.assetref_tail):
        return WIRE_11
    return WireProfile("custom", ASSETREF_IDX, ASSETREF_TAIL)


def detect_version(data: bytes):
    """Return '11.0' / '10.2' from a page's leading ``ver`` entry, or None.

    Pages start with ``short(classIndex)`` followed by the entries; ``ver`` is the
    first entry on every 10.x and 11.x page seen so far.  Anything else (e.g. the
    jar's ``metaInfo`` entry) returns None and the caller falls back to trying
    both profiles.
    """
    if len(data) < 8:
        return None
    try:
        r = Reader(data, 2)
        if r.i2() != -12:                  # first value must be a string
            return None
        ver = r.utf()
        if r.utf() != "ver":               # ... bound to the "ver" key
            return None
    except Exception:                      # noqa: BLE001 - not a recognisable page
        return None
    return "11.0" if ver.startswith("11") else "10.2"


def parse_entries(r: Reader, hints: int, wire: WireProfile = None) -> list:
    wire = wire or _current_wire()
    out = []
    while True:
        tag = r.i2()
        if tag == -3:
            return out
        node = parse_value(r, tag, hints, wire)
        out.append((r.utf(), node))


def parse_assetref(r: Reader, hints: int, wire: WireProfile = None) -> dict:
    wire = wire or _current_wire()
    d = {"type": r.i2(), "path": r.utf()}
    if not r.u1():
        d["assetId"] = r.utf()
    if wire.assetref_tail:                 # 11.x: opaque trailer, no desc/token
        d["tail"] = r.raw(wire.assetref_tail)
        return d
    if (hints & 0x201) == 513 and not r.u1():
        d["access"] = r.utf()
    if (hints & 0x101) == 257:
        if not r.u1():
            d["pathView"] = r.utf()
    if not r.u1():
        d["desc"] = r.utf()
    if (hints & 1) == 1:
        d["token"] = r.i2()
    return d


#: class index of g5.common.rep.AssetRef — differs between product versions
#: (10.x: 670, 11.0: 681).  Override with ``set_assetref_index`` when reading a
#: jar produced by another release; ``parse`` auto-detects and does not rely on
#: these globals.
ASSETREF_IDX = 670

#: number of trailing opaque bytes the AssetRef payload carries in this
#: release (0 for 10.x, 2 for 11.0).  Part of the version profile.
ASSETREF_TAIL = 0


def set_assetref_index(idx: int, tail: int = 0) -> None:
    global ASSETREF_IDX, ASSETREF_TAIL
    ASSETREF_IDX = int(idx)
    ASSETREF_TAIL = int(tail)


def set_version_profile(ver: str) -> str:
    """Select the recognised wire profile for a product version string."""
    global ASSETREF_IDX, ASSETREF_TAIL
    ver = (ver or "").strip()
    wire = wire_for_version(ver)
    ASSETREF_IDX, ASSETREF_TAIL = wire.assetref_idx, wire.assetref_tail
    return ver


def parse_value(r: Reader, tag: int, hints: int, wire: WireProfile = None):
    wire = wire or _current_wire()
    if tag == wire.assetref_idx:
        return ("assetref", parse_assetref(r, hints, wire))
    if tag > 0:
        return ("info", tag, parse_entries(r, hints, wire))
    if tag == -2:
        return ("null",)
    if tag == -4:
        n = r.i4()
        items = []
        for _ in range(n):
            sub = r.i2()
            items.append(parse_value(r, sub, hints, wire))
        return ("arr", items)
    if tag == -5:
        return ("bool", bool(r.u1()))
    if tag == -6:
        return ("byte", r.i1())
    if tag == -7:
        return ("short", r.i2())
    if tag == -8:
        return ("int", r.i4())
    if tag == -9:
        return ("long", r.i8())
    if tag == -10:
        return ("float", r.f4())
    if tag == -11:
        return ("double", r.f8())
    if tag == -12:
        return ("str", r.utf())
    if tag == -13:
        return ("pt", r.i4(), r.i4())
    if tag == -14:
        return ("dim", r.i4(), r.i4())
    if tag == -15:
        node = ("font", r.utf(), r.i2(), r.i2(), r.u1(), r.u1())
        if hints & 1:
            r.utf()
        return node
    if tag == -16:
        return ("map16", parse_entries(r, hints, wire))
    if tag == -22:
        return ("map22", parse_entries(r, hints, wire))
    if tag == -17:
        return ("rect", r.i2(), r.i2(), r.i2(), r.i2())
    if tag == -18:
        return ("big", r.utf())
    if tag == -21:
        return ("ts", r.i8())
    raise ValueError("unsupported tag %d at offset %d" % (tag, r.p))


def _parse_page(data: bytes, hints: int, wire: WireProfile):
    r = Reader(data)
    idx = r.i2()
    entries = parse_entries(r, hints, wire)
    if r.p != len(data):
        raise ValueError("trailing %d bytes" % (len(data) - r.p))
    return ("info", idx, entries)


def parse_ex(data: bytes, hints: int = 2, wire: WireProfile = None):
    """Parse a jar page entry and return ``(node, wire)``.

    Without an explicit ``wire`` the profile is sniffed from the page's ``ver``
    entry; if that fails the other known profile is tried before giving up
    (``metaInfo`` and other non-page bodies have no ``ver`` entry).
    """
    if wire is not None:
        return _parse_page(data, hints, wire), wire
    detected = detect_version(data)
    first = wire_for_version(detected) if detected else _current_wire()
    candidates = [first]
    for candidate in (WIRE_11, WIRE_10):
        if candidate != first and candidate not in candidates:
            candidates.append(candidate)
    first_error = None
    for candidate in candidates:
        try:
            return _parse_page(data, hints, candidate), candidate
        except Exception as exc:           # noqa: BLE001 - try the other release
            if first_error is None:
                first_error = exc
    raise first_error


def parse(data: bytes, hints: int = 2, wire: WireProfile = None):
    """Parse a jar page entry: short(classIndex) + entries + short(-3)."""
    node, _ = parse_ex(data, hints, wire)
    return node


def parse_data(data: bytes, hints: int = 2, wire: WireProfile = None):
    """Parse a raw writeData payload: entries + short(-3)."""
    wire = wire or _current_wire()
    r = Reader(data)
    entries = parse_entries(r, hints, wire)
    if r.p != len(data):
        raise ValueError("trailing %d bytes" % (len(data) - r.p))
    return entries


# --------------------------------------------------------------------------- writer
class Writer:
    __slots__ = ("b",)

    def __init__(self):
        self.b = bytearray()

    def short(self, v: int):
        self.b += struct.pack(">h", v)

    def int(self, v: int):
        self.b += struct.pack(">i", v)

    def utf(self, s: str):
        if len(s) < STR_CHUNK:
            self._utf1(s)
            return
        chunks = [s[i:i + STR_CHUNK] for i in range(0, len(s), STR_CHUNK)]
        for i, c in enumerate(chunks):
            self._utf1(c + MARK if i < len(chunks) - 1 else c)

    def _utf1(self, s: str):
        out = bytearray()
        for ch in s:
            o = ord(ch)
            if 0x01 <= o <= 0x7F:
                out.append(o)
            elif o <= 0x7FF:
                out.append(0xC0 | (o >> 6))
                out.append(0x80 | (o & 0x3F))
            else:
                out.append(0xE0 | (o >> 12))
                out.append(0x80 | ((o >> 6) & 0x3F))
                out.append(0x80 | (o & 0x3F))
        self.b += struct.pack(">H", len(out)) + out


def write_value(w: Writer, node, hints: int):
    t = node[0]
    if t == "info":
        w.short(node[1])
        write_entries(w, node[2], hints)
        w.short(-3)
    elif t == "assetref":
        write_assetref(w, node[1], hints)
    elif t == "null":
        w.short(-2)
    elif t == "arr":
        w.short(-4)
        w.int(len(node[1]))
        for el in node[1]:
            write_value(w, el, hints)
    elif t == "bool":
        w.short(-5)
        w.b.append(1 if node[1] else 0)
    elif t == "byte":
        w.short(-6)
        w.b += struct.pack(">b", node[1])
    elif t == "short":
        w.short(-7)
        w.short(node[1])
    elif t == "int":
        w.short(-8)
        w.int(node[1])
    elif t == "long":
        w.short(-9)
        w.b += struct.pack(">q", node[1])
    elif t == "float":
        w.short(-10)
        w.b += struct.pack(">f", node[1])
    elif t == "double":
        w.short(-11)
        w.b += struct.pack(">d", node[1])
    elif t == "str":
        w.short(-12)
        w.utf(node[1])
    elif t == "pt":
        w.short(-13)
        w.int(node[1])
        w.int(node[2])
    elif t == "dim":
        w.short(-14)
        w.int(node[1])
        w.int(node[2])
    elif t == "font":
        w.short(-15)
        w.utf(node[1])
        w.short(node[2])
        w.short(node[3])
        w.b += bytes([node[4] & 0xFF, node[5] & 0xFF])
    elif t in ("map16", "map22"):
        w.short(-16 if t == "map16" else -22)
        write_entries(w, node[1], hints)
        w.short(-3)
    elif t == "rect":
        w.short(-17)
        for v in node[1:]:
            w.short(v)
    elif t == "big":
        w.short(-18)
        w.utf(node[1])
    elif t == "ts":
        w.short(-21)
        w.b += struct.pack(">q", node[1])
    else:
        raise ValueError("unsupported node %r" % (node,))


def write_entries(w: Writer, entries, hints: int):
    for key, node in entries:
        write_value(w, node, hints)
        w.utf(key)


def write_assetref(w: Writer, d: dict, hints: int):
    # Nodes parsed from an 11.x page carry the opaque trailer; emit the 681
    # layout for them even when the caller's global profile is 10.2, so that
    # parse -> serialize stays byte-identical across releases.
    tail = b""
    idx = ASSETREF_IDX
    if ASSETREF_TAIL:
        tail = d.get("tail", b"\x00\x01"[:ASSETREF_TAIL])
    elif d.get("tail"):
        idx = WIRE_11.assetref_idx
        tail = d["tail"]
    w.short(idx)
    w.short(d["type"])
    w.utf(d["path"])
    if "assetId" not in d:
        w.b.append(1)
    else:
        w.b.append(0)
        w.utf(d["assetId"])
    if tail:
        w.b.extend(tail)
        return
    if (hints & 0x201) == 513:
        if "access" in d:
            w.b.append(0)
            w.utf(d["access"])
        else:
            w.b.append(1)
    if (hints & 0x101) == 257:
        if "pathView" in d:
            w.b.append(0)
            w.utf(d["pathView"])
        else:
            w.b.append(1)
    if "desc" not in d:
        w.b.append(1)
    else:
        w.b.append(0)
        w.utf(d["desc"])
    if (hints & 1) == 1:
        w.short(d.get("token", 0))


def serialize(node, hints: int = 2) -> bytes:
    w = Writer()
    write_value(w, node, hints)
    return bytes(w.b)


def write_data(entries, hints: int = 2) -> bytes:
    """Serialise a raw writeData payload (entries + terminating -3)."""
    w = Writer()
    write_entries(w, entries, hints)
    w.short(-3)
    return bytes(w.b)


# --------------------------------------------------------------------------- helpers
def is_info(node, idx=None) -> bool:
    if not node or node[0] != "info":
        return False
    return idx is None or node[1] == idx


def cls_of(node):
    return cname(node[1]) if node and node[0] == "info" else None


def entries(node):
    """Field pairs of an info node, or key/value pairs of a map node."""
    if not node:
        return []
    if node[0] == "info":
        return node[2]
    if node[0] in ("map16", "map22"):
        return node[1]
    return []


def get(node, key, default=None):
    for k, v in entries(node):
        if k == key:
            return v
    return default


def get_all(node, key):
    return [v for k, v in entries(node) if k == key]


def set_(node, key, value):
    """Set key, keeping its original position when it already exists."""
    e = node[2]
    for i, (k, _v) in enumerate(e):
        if k == key:
            e[i] = (k, value)
            return
    e.append((key, value))


def insert_before(node, key, before, value):
    e = node[2]
    for i, (k, _v) in enumerate(e):
        if k == before:
            e.insert(i, (key, value))
            return
    e.append((key, value))


def remove(node, key):
    node[2][:] = [(k, v) for k, v in node[2] if k != key]


def val(node, default=None):
    if node is None:
        return default
    t = node[0]
    if t in ("str", "big", "bool", "byte", "short", "int", "long", "float", "double", "ts"):
        return node[1]
    if t in ("dim", "pt"):
        return (node[1], node[2])
    if t == "assetref":
        return node[1]
    return default


def S(v: str):
    return ("str", v)


def B(v: bool):
    return ("bool", bool(v))


def I(v: int):
    return ("int", int(v))


def L(v: int):
    return ("long", int(v))


def SH(v: int):
    return ("short", int(v))


def BY(v: int):
    """Signed byte leaf; callers may pass 0..255 (raw bytes)."""
    v = int(v)
    if v > 127:
        v -= 256
    elif v < -128:
        v = ((v + 128) % 256) - 128
    return ("byte", v)


def BYTES(data: bytes):
    """Byte string as the array-of-bytes the product writes for byte[]."""
    return ARR([BY(b) for b in data])


def to_bytes(node) -> bytes:
    """Inverse of BYTES()."""
    return bytes((v[1] & 0xFF) for v in node[1])


def DIM(w: int, h: int):
    return ("dim", int(w), int(h))


def PT(x: int, y: int):
    return ("pt", int(x), int(y))


def ARR(items):
    return ("arr", list(items))


def INFO(cls_index: int, pairs):
    return ("info", cls_index, list(pairs))


def MAP(pairs):
    """Standard _M^K_/_M^V_ map node (keys must be strings)."""
    if not pairs:
        return ("map16", [("_M^K_", ARR([])), ("_M^V_", ARR([]))])
    return ("map16", [("_M^K_", ARR([S(k) for k, _ in pairs])),
                      ("_M^V_", ARR([v for _, v in pairs]))])


def ASSETREF(type_: int, path: str, asset_id: str | None = None):
    d = {"type": int(type_), "path": path}
    if asset_id:
        d["assetId"] = asset_id
    return ("assetref", d)


def MAP_STD(pairs):
    """Standard HashMap encoding: parallel key/value arrays under _M^K_/_M^V_."""
    pairs = list(pairs)
    keys = ARR([S(k) for k, _ in pairs])
    values = ARR([v for _, v in pairs])
    return ("map16", [("_M^K_", keys), ("_M^V_", values)])


def map_dict(node):
    """dict view of a standard map node, or None when it is a custom map."""
    if node is None or node[0] not in ("map16", "map22"):
        return None
    ks = vs = None
    for k, v in node[1]:
        if k == "_M^K_":
            ks = v
        elif k == "_M^V_":
            vs = v
    if ks is None or vs is None or ks[0] != "arr" or vs[0] != "arr":
        return None
    keys = [(x[1] if x[0] == "str" else x) for x in ks[1]]
    try:
        return dict(zip(keys, vs[1]))
    except TypeError:
        return None


def map_items(node):
    mm = map_dict(node)
    return list(mm.items()) if mm is not None else []


def map_get(node, key, default=None):
    mm = map_dict(node)
    return default if mm is None else mm.get(key, default)


def map_set(node, key, value):
    e = node[1]
    ks = vs = None
    for k, v in e:
        if k == "_M^K_":
            ks = v
        elif k == "_M^V_":
            vs = v
    if ks is None or vs is None:
        raise ValueError("not a standard map node")
    keys = [(x[1] if x[0] == "str" else x) for x in ks[1]]
    if key in keys:
        vs[1][keys.index(key)] = value
    else:
        ks[1].append(S(key))
        vs[1].append(value)


def to_py(node):
    """Plain python view for debugging / JSON dumps."""
    t = node[0]
    if t == "info":
        d = {"__class__": cname(node[1]), "__index__": node[1]}
        for k, v in node[2]:
            d[k] = to_py(v)
        return d
    if t == "arr":
        return [to_py(x) for x in node[1]]
    if t in ("map16", "map22"):
        mm = map_dict(node)
        if mm is not None:
            return {k: to_py(v) for k, v in mm.items()}
        return {"__raw_entries__": [[k, to_py(v)] for k, v in node[1]]}
    if t == "null":
        return None
    if t in ("str", "big", "bool", "byte", "short", "int", "long", "float", "double", "ts"):
        return node[1]
    if t == "dim":
        return {"width": node[1], "height": node[2]}
    if t == "pt":
        return {"x": node[1], "y": node[2]}
    if t == "rect":
        return {"x": node[1], "y": node[2], "w": node[3], "h": node[4]}
    if t == "font":
        return {"name": node[1], "style": node[2], "size": node[3]}
    if t == "assetref":
        return {"__assetref__": node[1]}
    return repr(node)


# --------------------------------------------------------------------------- files
def decode_db(raw: bytes, hints: int = 2):
    """Decode a server-side asset file (.db/.sqry/.conn): zlib(entries + -3)."""
    return parse_data(zlib.decompress(raw), hints)


def encode_db(entries, hints: int = 2, level: int = 6) -> bytes:
    """Server-side asset file encoding. Java's Deflater default (level 6) matches byte for byte."""
    return zlib.compress(write_data(entries, hints), level)
