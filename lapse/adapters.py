from __future__ import annotations

import re
from urllib.parse import urlsplit

from lapse.model import Event, Op, PROVENANCE_FILE, PROVENANCE_HTTP, PROVENANCE_SQL, ResourceAccess

_HTTP_READ_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
_HTTP_READ_NAME_HINTS = ("get", "list", "read", "fetch", "search", "find", "lookup", "view", "query")


def _infer_http_method(tool_name: str) -> str:
    lname = tool_name.lower()
    for h in _HTTP_READ_NAME_HINTS:
        if lname.startswith(h) or f"_{h}" in lname:
            return "GET"
    return "POST"  # conservative: an un-hinted HTTP tool may write


def http_access(event: Event) -> tuple[ResourceAccess, ...] | None:
    args = event.args
    target = args.get("url") or args.get("path") or args.get("endpoint") or args.get("uri") or args.get("base_url")
    if not target:
        return None
    method = args.get("method") or _infer_http_method(event.tool_name)
    path = urlsplit(str(target)).path or "/"
    op = Op.READ if str(method).upper() in _HTTP_READ_METHODS else Op.WRITE
    return (ResourceAccess(f"http:{path}", op, PROVENANCE_HTTP),)


def file_access(event: Event) -> tuple[ResourceAccess, ...] | None:
    args = event.args
    path = args.get("path")
    mode = args.get("mode")
    if not path or not mode:
        return None
    mode = str(mode)
    op = Op.READ if mode.startswith("r") and "+" not in mode else Op.WRITE
    return (ResourceAccess(f"file://{path}", op, PROVENANCE_FILE),)


_SQL_TEXT_ARG_KEYS = ("sql", "query", "statement")


def _sql_text(args: dict) -> str | None:
    for k in _SQL_TEXT_ARG_KEYS:
        text = args.get(k)
        if text:
            return text
    return None


_TABLE_RE = re.compile(r"\b(?:FROM|INTO|UPDATE|TABLE)\s+[`\"\[]?([A-Za-z_][\w.]*)", re.IGNORECASE)
_SQL_WRITE_KW = re.compile(r"\b(?:UPDATE|INSERT|DELETE|MERGE|REPLACE)\b", re.IGNORECASE)

try:
    import sqlglot as _sqlglot
    from sqlglot import exp as _sqlexp
    _HAVE_SQLGLOT = True
except Exception:  # pragma: no cover - exercised only when sqlglot is absent
    _HAVE_SQLGLOT = False


def _sql_access_regex(event: Event) -> tuple[ResourceAccess, ...] | None:
    text = _sql_text(event.args)
    if not text or not isinstance(text, str):
        return None
    leader = text.strip().split(None, 1)[0].upper() if text.strip() else ""
    if leader == "SELECT":
        op = Op.READ
    elif leader == "WITH":
        op = Op.WRITE if _SQL_WRITE_KW.search(text) else Op.READ
    else:
        op = Op.WRITE
    m = _TABLE_RE.search(text)
    table = m.group(1) if m else "?"
    return (ResourceAccess(f"sql:{table}", op, PROVENANCE_SQL),)


def _sqlglot_access(text: str) -> tuple[ResourceAccess, ...] | None:
    try:
        statements = _sqlglot.parse(text)
    except Exception:
        return None
    accesses: list[ResourceAccess] = []
    seen: set = set()
    for stmt in statements:
        if stmt is None:
            continue
        # The write target(s): the table named by the top-level INSERT/UPDATE/DELETE/MERGE.
        write_tables: set[str] = set()
        if isinstance(stmt, (_sqlexp.Insert, _sqlexp.Update, _sqlexp.Delete, _sqlexp.Merge)):
            target = stmt.this
            if isinstance(target, _sqlexp.Table):
                write_tables.add(target.name)
            elif target is not None:
                tbl = target.find(_sqlexp.Table)
                if tbl is not None:
                    write_tables.add(tbl.name)
        for tbl in stmt.find_all(_sqlexp.Table):
            name = tbl.name
            if not name:
                continue
            op = Op.WRITE if name in write_tables else Op.READ
            key = (name, op)
            if key in seen:
                continue
            seen.add(key)
            accesses.append(ResourceAccess(f"sql:{name}", op, PROVENANCE_SQL))
    return tuple(accesses) if accesses else None


def sql_access(event: Event) -> tuple[ResourceAccess, ...] | None:
    text = _sql_text(event.args)
    if not text or not isinstance(text, str):
        return None
    if _HAVE_SQLGLOT:
        resolved = _sqlglot_access(text)
        if resolved is not None:
            return resolved
    return _sql_access_regex(event)
