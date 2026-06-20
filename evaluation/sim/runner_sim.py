from __future__ import annotations

from evaluation.scenario import Label
from evaluation.scorecard import Scorecard
from evaluation.scorer import score_objective
from evaluation.sim.corpus_sim import sim_specs
from evaluation.sim.scenario_sim import run_sim
from evaluation.sim.sim_scorer import score_sim


def run_sim_corpus() -> list:
    return [run_sim(spec) for spec in sim_specs()]


def build_sim_scorecard(results: list | None = None) -> Scorecard:
    if results is None:
        results = run_sim_corpus()
    objective = score_objective([r.as_scenario_result() for r in results])
    sim = score_sim(results)
    sim_section = {"f1": sim.f1, "precision": sim.precision, "recall": sim.recall,
                   "fp": sim.fp, "fn": sim.fn, "missed_harm": sim.missed_harm,
                   "oracle_harm_runs": sim.oracle_harm_runs, "by_pattern": sim.by_pattern}
    try:
        from evaluation.sim.framework_tier import run_framework_cassettes
        fw = run_framework_cassettes()
        sim_section["framework"] = {
            "n": len(fw),
            "fp": sum(1 for r in fw if r.label is Label.SAFE and r.races),
            "fn": sum(1 for r in fw if r.label is Label.RACY and not r.races),
            "missed_harm": sum(1 for r in fw if r.oracle.harm and not r.races),
        }
    except (FileNotFoundError, ImportError):
        sim_section["framework"] = None
    return Scorecard(objective=objective, sim=sim_section)
