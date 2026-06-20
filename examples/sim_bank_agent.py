# examples/sim_bank_agent.py
"""Live: a real Cerebras LLM banking agent over the sim Bank; Lapse flags the race.
Run: python examples/sim_bank_agent.py   (needs CEREBRAS_API_KEY in .env)
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
assert os.environ.get("CEREBRAS_API_KEY"), "CEREBRAS_API_KEY missing"

from lapse.detect import detect
from evaluation.sim.apps.bank_agent import run_live
from evaluation.sim.bank import Bank
from lapse.resolve import resolve_trace


def main() -> None:
    bank = Bank(); bank.create_account(1, 100)
    trace, record = run_live(
        "Make two deposits to account 1 at the same time: $10 and $20. "
        "Issue BOTH deposit tool calls together in one step.", bank)
    resolve_trace(trace)
    races = detect(trace)
    print(f"tool calls={len(trace.events)} races={[(r.anomaly.value, r.confidence.value) for r in races]} "
          f"balance[1]={bank.read_balance(1)}")


if __name__ == "__main__":
    main()
