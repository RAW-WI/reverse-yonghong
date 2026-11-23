"""Resolve spec field names before writing element and query metadata."""


def columns_for(query):
    columns = []
    seen = set()
    for item in query.get("columns", []):
        item = {"name": item} if isinstance(item, str) else dict(item)
        name = item.get("name")
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError(f"查询 {query.get('name', '')} 的输出列缺名或重名: {name!r}")
        seen.add(name)
        kind = item.get("type", item.get("logical", "string"))
        if kind not in ("string", "number", "double", "int", "bool", "date", "timestamp"):
            raise ValueError(f"{name}: 未知列类型 {kind!r}")
        if item.get("logical", kind) != kind:
            raise ValueError(f"{name}: type 与 logical 冲突")
        columns.append(dict(item, type=kind))
    return columns


def table_columns(element, available):
    columns = element.get("cols", element.get("columns", []))
    if columns == "all":
        return list(available)
    if not isinstance(columns, list):
        raise ValueError(f"{element['name']}: cols/columns 需要列名列表或 all")
    return [c.get("col", c.get("name")) if isinstance(c, dict) else c for c in columns]


def check_elements(spec, schemas):
    names = set()
    data = spec.get("data", {})
    paths = [(q.get("folder") or spec["name"], q["name"]) for q in data.get("queries", [])]
    if len(paths) != len(set(paths)):
        raise ValueError("页面内多个查询使用了同一个查询资产路径")
    for element in spec.get("elements", []):
        name = element["name"]
        if name in names:
            raise ValueError(f"元素重名: {name}")
        names.add(name)
        index = element.get("query", 0)
        if type(index) is not int or not 0 <= index < len(schemas):
            raise ValueError(f"{name}: 查询索引 {index!r} 越界")
        available = schemas[index]
        kind = element.get("kind", "chart")
        if kind == "table":
            fields = table_columns(element, available)
            if not fields:
                raise ValueError(f"{name}: 表格没有绑定列")
            if element.get("rows") or element.get("measures"):
                raise ValueError(f"{name}: 当前 table 只支持明细列，矩阵请在 SQL 中透视")
        elif kind == "chart":
            series = element.get("series") or element.get("y", [])
            if not isinstance(series, list):
                raise ValueError(f"{name}: series 需要度量列表")
            fields = list(element.get("x", []))
            fields.extend(m.get("col") if isinstance(m, dict) else m for m in series)
        elif "col" in element:
            fields = [element["col"]]
        else:
            fields = []
        for field in fields:
            if not isinstance(field, str) or field not in available:
                raise ValueError(f"{name}: 查询 {index} 没有输出列 {field!r}")
