from __future__ import annotations

import pytest

from lapse.decorators import reads, writes, footprints_for, clear_footprints


@pytest.fixture(autouse=True)
def _clean():
    clear_footprints()
    yield
    clear_footprints()


def test_writes_registers_template():
    @writes("db://orders/{id}")
    def update_order(id):
        return id

    assert footprints_for("update_order") == [("write", "db://orders/{id}")]
    assert update_order(7) == 7  # decorator returns the function unchanged


def test_reads_and_writes_stack():
    @reads("db://accounts/{id}")
    @writes("db://accounts/{id}")
    def transfer(id):
        return id

    fps = footprints_for("transfer")
    assert ("read", "db://accounts/{id}") in fps
    assert ("write", "db://accounts/{id}") in fps


def test_unknown_tool_has_no_footprints():
    assert footprints_for("never_declared") == []
