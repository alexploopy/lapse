from __future__ import annotations

from lapse.model import (
    PROVENANCE_DECLARED,
    PROVENANCE_DEFAULT,
    PROVENANCE_FILE,
    PROVENANCE_HEURISTIC,
    PROVENANCE_HTTP,
    PROVENANCE_SQL,
    PROVENANCE_TEST,
    Event,
)
from lapse.resolve import INFERRED_PROVENANCES, resolve


def test_provenance_values_unchanged():
    assert PROVENANCE_DECLARED == "declared"
    assert PROVENANCE_HEURISTIC == "heuristic"
    assert PROVENANCE_DEFAULT == "default"
    assert PROVENANCE_TEST == "test"
    assert PROVENANCE_HTTP == "http"
    assert PROVENANCE_SQL == "sql"
    assert PROVENANCE_FILE == "file"


def test_inferred_provenances_built_from_constants():
    assert INFERRED_PROVENANCES == frozenset({PROVENANCE_HEURISTIC, PROVENANCE_DEFAULT})


def test_classify_read_tool_is_heuristic():
    (acc,) = resolve(Event(id="e", tool_name="get_balance", args={"account": 1}))
    assert acc.provenance == PROVENANCE_HEURISTIC


def test_unknown_tool_defaults_to_default_provenance():
    (acc,) = resolve(Event(id="e", tool_name="frobnicate", args={}))
    assert acc.provenance == PROVENANCE_DEFAULT
