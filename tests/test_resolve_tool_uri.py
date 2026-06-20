from __future__ import annotations

from lapse.model import Event
from lapse.resolve import TOOL_URI_SCHEME, resolve, tool_resource_uri


def test_scheme_value():
    assert TOOL_URI_SCHEME == "tool://"


def test_tool_resource_uri_with_and_without_ident():
    assert tool_resource_uri("deposit", 1) == "tool://deposit/1"
    assert tool_resource_uri("ping") == "tool://ping"


def test_heuristic_resource_id_uses_builder():
    (acc,) = resolve(Event(id="e", tool_name="charge", args={"account": 7}))
    assert acc.resource_id == tool_resource_uri("charge", 7) == "tool://charge/7"
