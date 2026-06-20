from __future__ import annotations

from lapse.serde import DEFAULT_TOOL_NAME, call_key, jsonable


def test_default_tool_name_value():
    assert DEFAULT_TOOL_NAME == "tool"


def test_call_key_is_order_independent_and_stable():
    assert call_key("deposit", {"b": 2, "a": 1}) == call_key("deposit", {"a": 1, "b": 2})
    assert call_key("deposit", {"a": 1, "b": 2}) == 'deposit|{"a": 1, "b": 2}'


def test_capture_and_cassette_share_one_canonicalization():
    from lapse.capture.langgraph import _call_key
    from lapse.cassette import _key

    assert _call_key("t", {"x": 1}) == _key("t", {"x": 1}) == call_key("t", {"x": 1})


def test_jsonable_passes_primitives_and_stringifies_objects():
    assert jsonable({"x": [1, 2]}) == {"x": [1, 2]}

    class C:
        def __repr__(self):
            return "C()"

    assert jsonable(C()) == "C()"
