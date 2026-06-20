from __future__ import annotations

from lapse import adapters
from lapse.model import Event, Op


def test_sql_text_arg_keys_constant():
    assert adapters._SQL_TEXT_ARG_KEYS == ("sql", "query", "statement")


def test_dead_read_leaders_constant_removed():
    assert not hasattr(adapters, "_SQL_READ_LEADERS")


def test_statement_arg_is_recognized_as_sql():
    # the "statement" alias must work via the same key list both code paths use
    acc = adapters.sql_access(Event(id="e", tool_name="run", args={"statement": "UPDATE acct SET x=1"}))
    assert acc is not None
    assert acc[0].op is Op.WRITE
