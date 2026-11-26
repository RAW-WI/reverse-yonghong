"""Filter-bar elements (筛选条): the wiring the product itself exports.

The reference page ``报告页面/发动机节拍详细数据.jar`` shows how a working
filter bar looks:

* the filters are **ordinary canvas elements** pinned to the top of the page
  (``FilterListElem`` / ``CalendarElem``), *not* the ``filterAreaElems`` list
  of a filter panel;
* the page carries ``filterArea=1``, ``hasFilterArea=false`` and
  ``commitType=-1`` – i.e. "draw the top controls as a bar, nothing else";
* the 提交 button is a ``CommitElem`` with ``commitType=2`` (提交) and an empty
  ``selectedOptions`` map: the server finds the tables to refresh through the
  "table -> filter" dependencies, so the button does not list them.

The three element templates in ``templates/filter_bar_*.bin`` were extracted
from a page built exactly in that shape and verified end to end: picking a
value in the 铸造产线 drop-down makes the product re-run the table query as

.. code-block:: sql

    SELECT ... FROM vividime.ads_qos_sand_analysis
    WHERE `production_line` = '铸造一线'
    GROUP BY ... ORDER BY ... LIMIT 5000000
"""
from __future__ import annotations

import copy
import os
import uuid

from . import g5io as G

HERE = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(HERE, "templates")

TEMPLATES = {
    "filterlist": "filter_bar_filterlist.bin",
    "date": "filter_bar_date.bin",
    "commit": "filter_bar_commit.bin",
}


def load(kind: str):
    """Load and clone one filter-bar element template."""
    path = os.path.join(TPL_DIR, TEMPLATES[kind])
    node = G.parse(open(path, "rb").read())
    G.set_(node, "id", G.S(str(uuid.uuid4())))
    return node


def _rename_cols(node, name: str, dtype: str = "string"):
    from .build import _rename_cols as rename

    rename(node, name, dtype)


def _place(node, spec):
    from .build import _place_filter

    return _place_filter(node, spec)


def make_filter(kind: str, spec: dict, qref):
    """Build one filter-bar control bound to ``qref`` / ``spec['col']``."""
    from .build import FILTER_DEFAULT_SIZE, _with_default_size

    spec = _with_default_size(spec, FILTER_DEFAULT_SIZE)
    node = load(kind)
    model = _place(node, spec)
    G.set_(model, "name", G.S(spec["name"]))
    if spec.get("label"):
        G.set_(model, "title", G.S(spec["label"]))
    holder_key = "fqinfo"
    holder = G.get(model, holder_key)
    if holder is None:
        raise ValueError("%s filter template without %s" % (kind, holder_key))
    G.set_(holder, "src", copy.deepcopy(qref))
    _rename_cols(holder, spec["col"], spec.get("col_type", "string"))
    return node


def make_commit(spec: dict):
    """Build the 查询 button of a filter bar (``commitType == 2``)."""
    from .build import BUTTON_DEFAULT_SIZE, _with_default_size

    spec = _with_default_size(spec, BUTTON_DEFAULT_SIZE)
    node = load("commit")
    model = _place(node, spec)
    label = spec.get("label", "查 询")
    G.set_(model, "name", G.S(spec["name"]))
    G.set_(model, "data", G.S(label))
    infos = G.get(model, "commitModels")
    proto = copy.deepcopy(infos[1][0])
    G.set_(proto, "commitType", G.I(2))
    G.set_(proto, "selectedOptions", G.MAP_STD([]))
    G.set_(model, "commitModels", G.ARR([proto]))
    commit_model = G.get(model, "commitModel")
    if commit_model is not None:
        G.set_(commit_model, "commitType", G.I(2))
    if G.get(model, "active") is not None:
        G.set_(model, "active", G.B(True))
    return node
