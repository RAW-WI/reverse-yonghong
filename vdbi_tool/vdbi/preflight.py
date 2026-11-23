"""Check MySQL ADS DDL, report SELECTs and element bindings without executing SQL."""
from __future__ import annotations

import re

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.annotate_types import annotate_types
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope
from sqlglot.schema import MappingSchema

from .bindings import check_elements, columns_for


# Treat MySQL strings, identifiers and comments as opaque when expanding BI parameters.
_TEMPLATE = re.compile(
    r"""'(?:\\.|''|[^'\\])*'|"(?:\\.|""|[^"\\])*"|`(?:``|[^`])*`"""
    r"|--(?=\s)[^\n]*|\#[^\n]*|/\*.*?\*/"
    r"|<(?P<close>/)?(?P<tag>\w+)>|\?\{(?P<param>\w+)\}", re.S)


def query_variants(query):
    declared = {}
    for param in query.get("params", []):
        name = param if isinstance(param, str) else param["name"]
        if name in declared or (isinstance(param, dict) and param.get("dtype", 2) != 2):
            raise ValueError(f"参数 {name} 重名或 dtype 不是 2")
        declared[name] = True
    sql = query["sql"]
    present, absent, blocks = [], [], []
    pos = 0
    for token in _TEMPLATE.finditer(sql):
        before = sql[pos:token.start()]
        present.append(before)
        if not blocks:
            absent.append(before)
        pos = token.end()
        tag, param = token["tag"], token["param"]
        if tag or param:
            if (tag or param) not in declared:
                raise ValueError(f"未声明 SQL 参数 {tag or param}")
            if tag:
                if token["close"]:
                    if not blocks or blocks.pop() != tag:
                        raise ValueError(f"参数块结束标签不匹配: {tag}")
                else:
                    blocks.append(tag)
                # Keep token boundaries when adjacent optional clauses are expanded.
                present.append(" ")
                if not blocks:
                    absent.append(" ")
                continue
        fragment = "'sample'" if param else token.group()
        present.append(fragment)
        if not blocks:
            absent.append(fragment)
    if blocks:
        raise ValueError(f"未关闭的参数块 {blocks[-1]}")
    return list(dict.fromkeys("".join(parts) + sql[pos:] for parts in (present, absent)))


def resolve_select(query, schema, database):
    if not isinstance(query, exp.Query):
        raise ValueError("需要 SELECT 查询")
    # The optimizer tolerates unknown tables even with a schema, e.g. COUNT(*).
    for scope in traverse_scope(query):
        for _, source in scope.selected_sources.values():
            if isinstance(source, exp.Table):
                table = source.copy()
                if database and not table.db:
                    table.set("db", exp.to_identifier(database))
                if len(table.parts) != schema.depth() or not schema.column_names(table):
                    raise ValueError(f"DDL 中缺少表或视图 {table.sql(dialect='mysql')}")
    resolved = qualify(query, schema=schema, db=database, dialect="mysql")
    return annotate_types(resolved, schema=schema, dialect="mysql")


def read_schema(ddl, database):
    schema = MappingSchema(dialect="mysql")
    for stmt in parse(ddl, read="mysql"):
        if isinstance(stmt, exp.Use):
            database = stmt.this.name
        elif isinstance(stmt, exp.Alter):
            raise ValueError("请提供 ALTER 生效后的完整 CREATE TABLE 结构")
        elif isinstance(stmt, exp.Create) and stmt.kind in ("TABLE", "VIEW"):
            target = stmt.this
            if isinstance(target, exp.Schema):
                table = target.this.copy()
                fields = {c.name: c.kind.sql(dialect="mysql") for c in target.expressions
                          if isinstance(c, exp.ColumnDef)}
            elif stmt.expression is not None:
                table = target.copy()
                view = resolve_select(stmt.expression, schema, database)
                fields = {c.alias_or_name: c.type.sql(dialect="mysql") for c in view.selects}
            else:
                raise ValueError(f"需要显式列定义: {target.sql()}")
            if not fields:
                raise ValueError(f"缺少列定义: {table.sql()}")
            if database and not table.db:
                table.set("db", exp.to_identifier(database))
            schema.add_table(table, fields)
    return schema


def type_family(dtype):
    if dtype in exp.DataType.NUMERIC_TYPES:
        return "number"
    if dtype in exp.DataType.TEXT_TYPES:
        return "string"
    if dtype in exp.DataType.TEMPORAL_TYPES:
        return "date"
    if dtype == exp.DataType.Type.BOOLEAN:
        return "bool"
    return "unknown"


def check(spec, ddl, database=None):
    data = spec["data"]
    if data.get("mode") != "live":
        raise ValueError("ADS 对接预检需要 data.mode=live")
    schema = read_schema(ddl, database)
    queries = data.get("queries") or [data]
    schemas = []
    checked = []
    warnings = []
    problems = []
    for index, query in enumerate(queries):
        name = query.get("name") or spec["name"]
        columns = columns_for(query)
        declared = {c["name"]: c["type"] for c in columns}
        schemas.append(declared)
        try:
            if not columns:
                raise ValueError("缺少查询输出列声明")
            for sql in query_variants(query):
                statements = [s for s in parse(sql, read="mysql") if s is not None]
                if len(statements) != 1 or not isinstance(statements[0], exp.Query):
                    raise ValueError("需要一条 SELECT 查询")
                stmt = statements[0]
                if any(c.is_star or not c.output_name for c in stmt.selects):
                    raise ValueError("请显式列出每个输出列，并为计算表达式指定别名")
                outputs = stmt.named_selects
                if len(set(outputs)) != len(outputs):
                    raise ValueError("SQL 输出列重名")
                resolved = resolve_select(stmt, schema, database)
                missing = declared.keys() - set(outputs)
                if missing:
                    raise ValueError(f"SQL 未输出 {', '.join(sorted(missing))}")
                for field, expr in zip(outputs, resolved.selects):
                    if field not in declared:
                        warnings.append(f"{name}: SQL 额外输出 {field}")
                        continue
                    expected = {"int": "number", "double": "number", "timestamp": "date"}.get(
                        declared[field], declared[field])
                    inferred = type_family(expr.type.this)
                    if inferred != expected:
                        warnings.append(f"{name}.{field}: SQL 推断 {inferred}，页面声明 {expected}，请核对类型")
            checked.append(name)
        except (ValueError, SqlglotError) as exc:
            problems.append(f"查询 {index} {name}: {exc}")
    try:
        check_elements(spec, schemas)
    except ValueError as exc:
        problems.append(str(exc))
    return {"ok": not problems, "checked_queries": checked, "problems": problems,
            "warnings": list(dict.fromkeys(warnings))}
