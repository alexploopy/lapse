from __future__ import annotations

import os
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv
    load_dotenv(_REPO_ROOT / ".env")
except ImportError:
    pass

pytestmark = pytest.mark.llm
HAVE_KEY = bool(os.environ.get("CEREBRAS_API_KEY"))


@pytest.mark.skipif(not HAVE_KEY, reason="CEREBRAS_API_KEY not set")
def test_record_cassettes_from_live_runs():
    """Regenerate the committed cassettes from REAL live runs (run with -m llm)."""
    from evaluation.sim.apps.bank_agent import run_live
    from evaluation.sim.bank import Bank
    from evaluation.sim.record_replay import CASSETTE_DIR, record_to_json

    CASSETTE_DIR.mkdir(exist_ok=True)
    cases = {
        "racy": ("Make two deposits to account 1 at the same time: $10 and $20. "
                 "Issue BOTH deposit tool calls together in one step.",
                 lambda: _bank({1: 100})),
        "safe": ("Deposit $10 to account 1 and $20 to account 2 at the same time. "
                 "Issue both deposit tool calls together in one step.",
                 lambda: _bank({1: 100, 2: 100})),
    }
    for name, (prompt, mkbank) in cases.items():
        _, record = run_live(prompt, mkbank())
        assert record.decisions, f"{name}: model issued no tool calls"
        (CASSETTE_DIR / f"{name}.json").write_text(record_to_json(record), encoding="utf-8")
        from evaluation.sim.record_replay import replay
        from lapse.detect import detect
        from lapse.resolve import resolve_trace
        vbank = mkbank()
        vtrace = replay(record, vbank)
        resolve_trace(vtrace)
        flagged = bool(detect(vtrace))
        assert flagged == (name == "racy"), f"{name} cassette did not reproduce its label (flagged={flagged})"


def _bank(initial):
    from evaluation.sim.bank import Bank
    b = Bank()
    for acct, bal in initial.items():
        b.create_account(acct, bal)
    return b
