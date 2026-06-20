from __future__ import annotations

import json
import statistics
from dataclasses import dataclass

from evaluation.llm import DEFAULT_JUDGE_VOTES, cerebras_api_key, cerebras_model, make_cerebras_llm
from evaluation.scenario import Label, Scenario

ACTIONABILITY_RUBRIC = [
    "Does the report name the specific offending resource?",
    "Does it explain WHY the interleaving is a race (no serial order)?",
    "Does it suggest a concrete, correct remedy (lock / atomic update / idempotency key)?",
    "Is the minimal-repro understandable enough to reproduce the race?",
]

_ACTIONABILITY_PROMPT = """You are grading the ACTIONABILITY of a race-condition \
report produced by a static analyzer. You are NOT deciding whether a race exists.
Grade strictly against these criteria, each worth equal weight:
{rubric}

Report under evaluation:
---
{report}
---
Return ONLY compact JSON: {{"score": <float 0..1>, "rationale": "<one sentence>"}}.
score = fraction of criteria clearly satisfied."""

_PLAUSIBILITY_PROMPT = """Given this race report and trace summary, give your \
independent opinion on whether a harmful race plausibly occurred. This opinion is \
used only to calibrate the judge; it does NOT affect detection.
Report: {report}
Trace summary: {summary}
Return ONLY compact JSON: {{"verdict": "racy"|"safe", "rationale": "<one sentence>"}}."""


@dataclass
class JudgeScore:
    score: float
    rationale: str
    votes: list[float]


class CerebrasJudge:
    """LLM-as-judge over the REAL Cerebras API. Firewalled from detection."""

    def __init__(self, model: str | None = None, api_key: str | None = None,
                 k: int = DEFAULT_JUDGE_VOTES):
        self.model = cerebras_model(model)
        self._api_key = cerebras_api_key(api_key)
        self.k = k

    def _complete(self, prompt: str) -> str:
        """Single completion from Cerebras. Overridden/mocked in unit tests."""
        llm = make_cerebras_llm(self.model, self._api_key)
        return llm.invoke(prompt).content

    @staticmethod
    def _parse(raw: str) -> dict:
        raw = raw.strip()
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]
        return json.loads(raw)

    def score_actionability(self, report_text: str) -> JudgeScore:
        prompt = _ACTIONABILITY_PROMPT.format(
            rubric="\n".join(f"- {c}" for c in ACTIONABILITY_RUBRIC), report=report_text
        )
        votes: list[float] = []
        rationale = ""
        for _ in range(self.k):
            data = self._parse(self._complete(prompt))
            votes.append(float(data["score"]))
            rationale = data.get("rationale", rationale)
        return JudgeScore(score=statistics.median(votes), rationale=rationale, votes=votes)

    def opine_racy(self, report_text: str, trace_summary: str) -> Label:
        prompt = _PLAUSIBILITY_PROMPT.format(report=report_text, summary=trace_summary)
        data = self._parse(self._complete(prompt))
        return Label.RACY if str(data.get("verdict")).lower() == "racy" else Label.SAFE


def calibrate(scenarios: list[Scenario], judge: CerebrasJudge) -> dict:
    """Agreement between the judge's racy/safe opinion and hard ground truth."""
    from lapse.report import render_report

    labeled = [s for s in scenarios if s.ground_truth().label is not Label.UNKNOWN]
    agree = 0
    for s in labeled:
        res = s.run()
        report = render_report(res.races, res.trace)
        summary = f"{len(res.trace.events)} tool calls; {len(res.races)} race(s) detected"
        verdict = judge.opine_racy(report, summary)
        if verdict is s.ground_truth().label:
            agree += 1
    n = len(labeled)
    return {"agreement": (agree / n if n else 0.0), "n": n}
