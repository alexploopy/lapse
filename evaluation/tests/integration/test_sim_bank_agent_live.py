from __future__ import annotations

import os
import time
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
_HINTS = ("429", "queue", "rate", "timeout", "too many")


def _run(prompt, bank):
    from evaluation.sim.apps.bank_agent import run_live
    last = None
    for attempt in range(3):
        try:
            return run_live(prompt, bank)
        except Exception as e:  # noqa: BLE001
            if any(h in str(e).lower() for h in _HINTS):
                last = e; time.sleep(2 * (attempt + 1)); continue
            raise
    pytest.skip(f"Cerebras transient/rate-limit: {last}")


@pytest.mark.skipif(not HAVE_KEY, reason="CEREBRAS_API_KEY not set (real-LLM live test)")
def test_live_racy_same_account_is_flagged():
    from lapse.detect import detect
    from evaluation.sim.bank import Bank
    from lapse.resolve import resolve_trace
    bank = Bank(); bank.create_account(1, 100)
    trace, record = _run(
        "Make two deposits to account 1 at the same time: $10 and $20. "
        "Issue BOTH deposit tool calls together in one step.", bank)
    resolve_trace(trace)
    races = detect(trace)
    assert len(trace.events) >= 2
    assert any(r.resource_id == "tool://deposit/1" for r in races), [e.tool_name for e in trace.events]


@pytest.mark.skipif(not HAVE_KEY, reason="CEREBRAS_API_KEY not set (real-LLM live test)")
def test_live_safe_distinct_accounts_is_clean():
    from lapse.detect import detect
    from evaluation.sim.bank import Bank
    from lapse.resolve import resolve_trace
    bank = Bank(); bank.create_account(1, 100); bank.create_account(2, 100)
    trace, record = _run(
        "Deposit $10 to account 1 and $20 to account 2 at the same time. "
        "Issue both deposit tool calls together in one step.", bank)
    resolve_trace(trace)
    assert detect(trace) == []   # disjoint accounts -> no shared-resource race
