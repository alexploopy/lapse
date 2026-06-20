from __future__ import annotations

from evaluation.corpus_curated import curated_scenarios
from evaluation.corpus_mutation import DEFAULT_N_MUTATION, DEFAULT_SEED, mutation_scenarios
from evaluation.scenario import ScenarioResult
from evaluation.scorecard import Scorecard
from evaluation.scorer import score_objective
from lapse.report import render_report


def run_tier(tier: str, seed: int = DEFAULT_SEED, n_mutation: int = DEFAULT_N_MUTATION) -> list[ScenarioResult]:
    scenarios = []
    if tier in ("curated", "all"):
        scenarios += curated_scenarios()
    if tier in ("mutation", "all"):
        scenarios += mutation_scenarios(n=n_mutation, seed=seed)
    if not scenarios:
        raise ValueError(f"unknown tier {tier!r}")
    return [s.run() for s in scenarios]


def build_scorecard(results: list[ScenarioResult], judge=None) -> Scorecard:
    objective = score_objective(results)
    actionability = None
    if judge is not None:
        scores = []
        for r in results:
            if r.races:
                report = render_report(r.races, r.trace)
                scores.append(judge.score_actionability(report).score)
        if scores:
            actionability = {"mean": sum(scores) / len(scores), "n": len(scores)}
    return Scorecard(objective=objective, actionability=actionability)


def below_threshold(scorecard: Scorecard, min_f1: float) -> bool:
    return scorecard.objective.f1 < min_f1
