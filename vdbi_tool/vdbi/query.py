"""Build **live** query assets (``.sqry``) that read from a real data source.

An exported template jar carries an embedded snapshot (``AssetRef(16902)`` and a
``.eqry`` payload inside the page), so the page still shows data after import but
never touches the database again.

A *live* page instead references a query asset that stays on the server
(``AssetRef(16897, '<folder>/<name>')``): every time the page is opened the
server runs that query against the configured connection.  This module
synthesises such a query asset, mirroring the layout the product itself writes
for a SQL query (``QueryAsset.SQL == 16897``).
"""
from __future__ import annotations

import uuid
import zlib

from . import g5io as G

# class index of the generic JDBC query (``g5.qry.jdbc.DefJDBCQuery``)
SQL_QUERY_INDEX = 156
I_ASSET_PROPS = 787
I_COLINFO = 8
I_QRY_ACCESS = 1101
I_QRY_META = 1129

# logical type -> (dim, dtype byte, db_type int); mirrors build.DTYPE
DTYPE = {
    "string": (True, 2, 12),
    "bool": (True, 3, -7),
    "number": (False, 10, 3),
    "double": (False, 5, 3),
    "int": (False, 11, -5),
    "timestamp": (True, 12, 93),
    "date": (True, 12, 93),
}


def colinfo(name: str, logical: str = "string", dim: bool | None = None):
    """A ``#8`` column definition as written by the product."""
    dim_default, dtype, db_type = DTYPE.get(logical, DTYPE["string"])
    pairs = [
        ("db_type", G.I(db_type)),
        ("frags", G.BY(-1)),
        ("isAdvance", G.B(False)),
        ("name", G.S(name)),
        ("dtype", G.BY(dtype)),
        ("dim", G.B(dim_default if dim is None else dim)),
    ]
    return G.INFO(I_COLINFO, pairs)


def param_info(name: str, dtype: int = 2):
    """A ``g5.db.ParamInfo`` (#52) as the product writes query parameters."""
    return G.INFO(52, [("isAdvance", G.B(False)), ("editable", G.B(True)), ("name", G.S(name)),
                       ("direct", G.BY(1)), ("dtype", G.BY(dtype)), ("strategy", G.B(True)),
                       ("defaultType", G.BY(0))])


def sql_query_entries(sql: str, columns, connection_path: str,
                      connection_id: str | None = None, query_id: str | None = None,
                      srows: int = 5000, params=None):
    """Entries of a SQL query asset (``.sqry`` before compression).

    ``columns`` is a list of ``{"name", "type"}``; ``type`` is one of
    ``string/number/int/double/bool/timestamp``.
    """
    bcols = [colinfo(c["name"], c.get("type", "string"), c.get("dim")) for c in columns]
    param_infos = [param_info(p if isinstance(p, str) else p["name"],
                              (2 if isinstance(p, str) else p.get("dtype", 2)))
                   for p in (params or [])]
    return [
        ("ver", G.S("10.2")),
        ("props", G.INFO(I_ASSET_PROPS, [("id", G.S(query_id or str(uuid.uuid4())))])),
        ("_T_", G.S("_HD_")),
        ("folders", G.ARR([])),
        ("access", G.INFO(I_QRY_ACCESS, [("cols", G.ARR([]))])),
        ("scols", G.ARR([])),
        ("srows", G.I(srows)),
        ("bcols", G.ARR(bcols)),
        ("manualSort", G.ARR([])),
        ("params", G.ARR(param_infos)),
        ("showHiddenCols", G.B(False)),
        ("hiers", G.ARR([])),
        ("sql", G.S(sql)),
        ("offline", G.B(False)),
        ("ref", G.ASSETREF(16903, connection_path, connection_id)),
        ("sortType", G.BY(0)),
        ("meta", G.INFO(I_QRY_META, [("cols", G.ARR([])), ("dictionaries", G.ARR([]))])),
        ("merge", G.B(True)),
        ("aggrCols", G.ARR([])),
        ("prohibitDownLoad", G.B(False)),
        ("hintValue", G.S("")),
        ("sqlParser", G.B(True)),
        ("qfolders", G.ARR([])),
    ]


def encode_query_file(entries) -> bytes:
    """Bytes of a standalone ``.sqry`` file on disk (zlib, no class index)."""
    return zlib.compress(G.write_data(entries, 2), 6)


def encode_query_entry(entries, index: int = SQL_QUERY_INDEX) -> bytes:
    """Bytes of a query asset **inside a jar**: class index + writeData(STORE_EXPORT).

    ``g5.dep.Pack.writeInfo`` does ``writeShort(info.getIndex()); writeData(..., 130)``
    for every asset it bundles, while the on-disk ``.sqry`` keeps the bare payload.
    """
    import struct

    return struct.pack(">h", index) + G.write_data(entries, 130)
