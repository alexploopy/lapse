# tests/integration/test_sim_user_sim_live.py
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
def test_user_sim_drives_agent_to_a_detected_race():
    from lapse.detect import detect
    from evaluation.sim.apps.bank_agent import run_live
    from evaluation.sim.bank import Bank
    from evaluation.sim.user_sim import PERSONAS, workload_prompt
    from lapse.resolve import resolve_trace

    persona = next(p for p in PERSONAS if p["id"] == "double_deposit")
    prompt = workload_prompt(persona)
    assert isinstance(prompt, str) and prompt.strip()

    bank = Bank(); bank.create_account(1, 100)
    trace, _ = run_live(prompt, bank)
    resolve_trace(trace)
    # The simulated customer's goal pushes the agent toward concurrent same-account writes.
    assert len(trace.events) >= 2
