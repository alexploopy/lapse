from __future__ import annotations

from lapse.model import Event, Op
from lapse.adapters import http_access, file_access


def _ev(args, tool="call"):
    return Event(id="e", tool_name=tool, args=args)


def test_http_get_is_read():
    (a,) = http_access(_ev({"method": "GET", "url": "https://api.x.com/orders/42?q=1"}))
    assert a.op is Op.READ
    assert a.resource_id == "http:/orders/42"
    assert a.provenance == "http"


def test_http_post_is_write_same_resource_as_get():
    (get,) = http_access(_ev({"method": "GET", "url": "https://api.x.com/orders/42"}))
    (post,) = http_access(_ev({"method": "POST", "path": "/orders/42"}))
    assert post.op is Op.WRITE
    assert post.resource_id == get.resource_id  # method-agnostic id => they conflict


def test_http_not_applicable_without_method():
    # With target but no method or hint, infer POST (conservative for un-hinted tools)
    assert http_access(_ev({"url": "https://x/y"})) is not None
    # Without target, still returns None
    assert http_access(_ev({"customer_id": "c1"})) is None


def test_file_read_vs_write_by_mode():
    (r,) = file_access(_ev({"path": "/tmp/a.txt", "mode": "r"}))
    (w,) = file_access(_ev({"path": "/tmp/a.txt", "mode": "w"}))
    (rw,) = file_access(_ev({"path": "/tmp/a.txt", "mode": "r+"}))
    assert r.op is Op.READ
    assert w.op is Op.WRITE
    assert rw.op is Op.WRITE  # r+ opens for update => treat as write
    assert r.resource_id == "file:///tmp/a.txt"
    assert r.provenance == "file"


def test_file_not_applicable_without_mode():
    assert file_access(_ev({"path": "/tmp/a.txt"})) is None


from lapse.adapters import sql_access  # noqa: E402


def test_sql_select_is_read():
    (a,) = sql_access(_ev({"sql": "SELECT * FROM orders WHERE id = 42"}))
    assert a.op is Op.READ
    assert a.resource_id == "sql:orders"
    assert a.provenance == "sql"


def test_sql_update_is_write():
    (a,) = sql_access(_ev({"query": "UPDATE accounts SET balance = 0 WHERE id = 1"}))
    assert a.op is Op.WRITE
    assert a.resource_id == "sql:accounts"


def test_sql_insert_into_table():
    (a,) = sql_access(_ev({"sql": "INSERT INTO charges (amt) VALUES (10)"}))
    assert a.op is Op.WRITE
    assert a.resource_id == "sql:charges"


def test_sql_not_applicable_without_sql():
    assert sql_access(_ev({"path": "/x"})) is None


def test_sql_cte_with_update_is_write():
    acc = sql_access(_ev({"sql": "WITH recent AS (SELECT id FROM orders) UPDATE accounts SET n=1"}))
    # sqlglot returns one ResourceAccess per touched table; the update target must be a WRITE
    assert any(a.op is Op.WRITE and a.resource_id == "sql:accounts" for a in acc)


def test_sql_pure_cte_select_is_read():
    (a,) = sql_access(_ev({"sql": "WITH t AS (SELECT 1) SELECT * FROM t"}))
    assert a.op is Op.READ
