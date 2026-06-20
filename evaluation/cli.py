from __future__ import annotations

import click

from lapse.cli import EXIT_RACE_FOUND  # exit 66; the harness reuses the product's gate code
from evaluation.corpus_mutation import DEFAULT_N_MUTATION, DEFAULT_SEED


@click.group()
def cli() -> None:
    """Lapse evaluation harness — measures Lapse's OWN detection precision/recall.

    This is internal QA, NOT a feature you run on your own agents. It is not part
    of the shipped `lapse` package.
    """


@cli.command("run")
@click.option("--tier", type=click.Choice(["curated", "mutation", "all", "sim"]),
              default="curated", show_default=True)
@click.option("--judge", type=click.Choice(["on", "off"]), default="off", show_default=True)
@click.option("--seed", default=DEFAULT_SEED, show_default=True, type=int)
@click.option("--n-mutation", default=DEFAULT_N_MUTATION, show_default=True, type=int)
@click.option("--min-f1", default=0.0, show_default=True, type=float,
              help=f"Exit {EXIT_RACE_FOUND} if objective F1 is below this.")
@click.option("--out", type=click.Path(dir_okay=False), default=None,
              help="Write the scorecard JSON to this path.")
def eval_run(tier, judge, seed, n_mutation, min_f1, out):
    """Run a tier and print/write a scorecard."""
    if tier == "sim":
        from evaluation.sim.runner_sim import build_sim_scorecard
        scorecard = build_sim_scorecard()
        if out:
            with open(out, "w", encoding="utf-8") as f:
                f.write(scorecard.to_json())
        click.echo(scorecard.to_markdown())
        if scorecard.objective.f1 < min_f1:
            raise SystemExit(EXIT_RACE_FOUND)
        return

    from evaluation.runner import below_threshold, build_scorecard, run_tier

    judge_obj = None
    if judge == "on":
        from evaluation.judge import CerebrasJudge
        judge_obj = CerebrasJudge()
    results = run_tier(tier, seed=seed, n_mutation=n_mutation)
    scorecard = build_scorecard(results, judge=judge_obj)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(scorecard.to_json())
    click.echo(scorecard.to_markdown())
    if below_threshold(scorecard, min_f1):
        raise SystemExit(EXIT_RACE_FOUND)


@cli.command("score")
@click.argument("scorecard_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--format", "fmt", type=click.Choice(["markdown", "html", "json"]),
              default="markdown", show_default=True)
def eval_score(scorecard_path, fmt):
    """Re-render a saved scorecard JSON."""
    import json as _json

    from evaluation.scorecard import Scorecard, UsabilityReport
    from evaluation.scorer import ObjectiveScore

    with open(scorecard_path, encoding="utf-8") as f:
        data = _json.load(f)
    obj = ObjectiveScore(**data["objective"])
    usability = UsabilityReport(**data["usability"]) if data.get("usability") else None
    scorecard = Scorecard(objective=obj, actionability=data.get("actionability"),
                          judge_calibration=data.get("judge_calibration"), usability=usability)
    if fmt == "json":
        click.echo(scorecard.to_json())
    elif fmt == "html":
        click.echo(scorecard.to_html())
    else:
        click.echo(scorecard.to_markdown())


def main() -> None:
    cli()
