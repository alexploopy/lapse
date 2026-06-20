from __future__ import annotations

import pytest

from lapse.adapters import sql_access
from lapse.model import Event, Op

sqlglot = pytest.importorskip("sqlglot")


def _ev(sql):
    return Event(id="e", tool_name="db", args={"sql": sql})


def _resources(accesses):
    return {(a.resource_id, a.op) for a in accesses}


def test_update_with_join_resolves_both_tables():
    acc = sql_access(_ev(
        "UPDATE orders SET total = total + items.price "
        "FROM items WHERE orders.id = items.order_id"))
    res = _resources(acc)
    assert ("sql:orders", Op.WRITE) in res     # the updated table is a WRITE
    assert ("sql:items", Op.READ) in res       # the joined table is a READ


def test_insert_select_classifies_target_write_source_read():
    acc = sql_access(_ev("INSERT INTO archive SELECT * FROM orders"))
    res = _resources(acc)
    assert ("sql:archive", Op.WRITE) in res
    assert ("sql:orders", Op.READ) in res


def test_plain_select_is_read():
    acc = sql_access(_ev("SELECT balance FROM accounts WHERE id = 1"))
    assert _resources(acc) == {("sql:accounts", Op.READ)}


# add to the same file — the fallback path must not require sqlglot
def test_regex_fallback_when_sqlglot_absent(monkeypatch):
    import lapse.adapters as adapters
    monkeypatch.setattr(adapters, "_HAVE_SQLGLOT", False)
    acc = adapters.sql_access(_ev("UPDATE acct SET balance = 5 WHERE id = 1"))
    assert acc is not None
    assert any(a.op is Op.WRITE and a.resource_id == "sql:acct" for a in acc)
