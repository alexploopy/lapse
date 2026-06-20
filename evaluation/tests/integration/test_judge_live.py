from __future__ import annotations

import os
from pathlib import Path

import pytest

# Load the repo .env at MODULE scope so skipif can see the key (it lives in
# .env, not the exported environment). Safe no-op if dotenv/.env is absent.
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass

pytestmark = pytest.mark.llm

HAVE_KEY = bool(os.environ.get("CEREBRAS_API_KEY"))


@pytest.mark.skipif(not HAVE_KEY, reason="CEREBRAS_API_KEY not set (real-LLM live test)")
def test_live_judge_scores_a_real_report():
    import time

    from lapse.detect import detect
    from evaluation.judge import CerebrasJudge
    from evaluation.scenario import Scenario, ScenarioSpec
    from lapse.report import render_report
    from lapse.resolve import resolve_trace

    s = Scenario(ScenarioSpec(id="live", backend="sqlite", pattern="write_write"))
    trace = s.run().trace
    resolve_trace(trace)
    report = render_report(detect(trace), trace)

    judge = CerebrasJudge(k=1)
    hints = ("429", "queue", "rate", "timeout", "too many")
    last_err = None
    for attempt in range(3):
        try:
            score = judge.score_actionability(report)
            break
        except Exception as e:  # noqa: BLE001 — classify transient API failures
            if any(h in str(e).lower() for h in hints):
                last_err = e
                time.sleep(2 * (attempt + 1))
                continue
            raise
    else:
        import pytest as _pytest
        _pytest.skip(f"Cerebras transient/rate-limit after retries: {last_err}")
    assert 0.0 <= score.score <= 1.0
