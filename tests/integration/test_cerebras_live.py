from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

# Load the repo .env at MODULE scope so skipif can see the key (it lives in .env,
# not the exported environment). Safe no-op if python-dotenv or .env is absent.
_REPO_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    load_dotenv(_REPO_ROOT / ".env")
except Exception:
    pass

pytestmark = pytest.mark.llm

HAVE_KEY = bool(os.environ.get("CEREBRAS_API_KEY"))
_RATE_LIMIT_HINTS = ("429", "queue", "rate", "timeout", "too many")


@pytest.mark.skipif(not HAVE_KEY, reason="CEREBRAS_API_KEY not set (real-LLM live test)")
def test_cerebras_live_agent_induces_detected_race():
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))
    from examples.cerebras_agent import run_once  # real agent; imports langchain-cerebras

    last_err = None
    result = None
    for attempt in range(3):
        try:
            result = run_once()
            break
        except Exception as e:  # noqa: BLE001 — classify transient API failures
            if any(h in str(e).lower() for h in _RATE_LIMIT_HINTS):
                last_err = e
                time.sleep(2 * (attempt + 1))
                continue
            raise
    if result is None:
        pytest.skip(f"Cerebras transient/rate-limit after retries: {last_err}")

    # The REAL LLM made real tool calls, captured by Lapse.
    assert result["n_tools"] >= 2, result
    assert all(name == "deposit" for name in result["tool_names"]), result
    # Lapse flagged the race the real agent induced on the shared account.
    assert result["raced_on_account_1"], result
    assert "write-write" in result["race_anomalies"], result
    # The real side effect actually ran.
    assert result["final_balance_1"] > 0, result
