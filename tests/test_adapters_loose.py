from __future__ import annotations

from lapse.adapters import http_access, sql_access
from lapse.model import Event, Op


def _ev(tool="t", **args):
    return Event(id="e", tool_name=tool, args=args)


def test_http_infers_get_from_tool_name_without_method():
    acc = http_access(_ev("get_account", url="https://api.test/accounts/1"))
    assert acc == (acc[0],) and acc[0].resource_id == "http:/accounts/1" and acc[0].op is Op.READ


def test_http_infers_write_from_tool_name_and_endpoint_arg():
    acc = http_access(_ev("charge_customer", endpoint="https://api.test/charges"))
    assert acc[0].resource_id == "http:/charges" and acc[0].op is Op.WRITE


def test_http_uri_and_base_url_args_recognized():
    assert http_access(_ev("fetch", uri="https://api.test/x", method="GET"))[0].op is Op.READ
    assert http_access(_ev("post_it", base_url="https://api.test/y"))[0].op is Op.WRITE


def test_http_none_when_no_target():
    assert http_access(_ev("noop", foo=1)) is None


def test_sql_accepts_statement_arg():
    acc = sql_access(_ev("db", statement="UPDATE acct SET balance=5 WHERE id=1"))
    assert acc is not None and any(a.op is Op.WRITE for a in acc)
