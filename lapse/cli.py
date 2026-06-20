from __future__ import annotations

import click

from .detect import detect
from .model import trace_from_json
from .report import render_report
from .resolve import resolve_trace
from lapse.provoke import DEFAULT_SEEDS

EXIT_RACE_FOUND = 66


@click.group()
@click.version_option(package_name="lapse")
def cli() -> None:
    """Lapse — a race-condition detector for AI agents."""


@cli.command()
@click.argument("trace_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--format", "fmt", type=click.Choice(["text", "json", "sarif", "html"]),
              default="text", show_default=True, help="Output format.")
@click.option("--fail-on", "fail_on", type=click.Choice(["none", "low", "medium", "high"]),
              default="low", show_default=True,
              help="Minimum severity that fails the build (none disables exit 66).")
@click.option("--min-confidence", "min_confidence",
              type=click.Choice(["observed", "potential", "provoked"]),
              default="observed", show_default=True,
              help="Minimum confidence level included in gate evaluation.")
@click.option("--baseline", "baseline_path", type=click.Path(exists=False), default=None,
              help="Path to a baseline JSON file (from `lapse baseline`). Known races are "
                   "suppressed from the gate (still printed).")
def report(trace_path: str, fmt: str, fail_on: str, min_confidence: str,
           baseline_path: str | None) -> None:
    """Detect races in a recorded TRACE_PATH (JSON) and print a report."""
    import json as _json

    from .report_html import render_html
    from .sarif import to_sarif
    from lapse.baseline import gate, load_baseline

    with open(trace_path, encoding="utf-8") as f:
        trace = trace_from_json(f.read())
    resolve_trace(trace)
    races = detect(trace)

    if fmt == "json":
        click.echo(_json.dumps([r.to_dict() for r in races], indent=2))
    elif fmt == "sarif":
        click.echo(_json.dumps(to_sarif(races, trace, trace_uri=trace_path), indent=2))
    elif fmt == "html":
        click.echo(render_html(races, trace))
    else:
        click.echo(render_report(races, trace))

    baseline = load_baseline(baseline_path)
    failing = gate(races, fail_on=fail_on, min_confidence=min_confidence, baseline=baseline)
    if failing:
        raise SystemExit(EXIT_RACE_FOUND)


@cli.command()
@click.argument("trace_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--out", "out_path", type=click.Path(dir_okay=False), required=True,
              help="Where to write the baseline JSON file.")
def baseline(trace_path: str, out_path: str) -> None:
    """Write a baseline from TRACE_PATH so known races are suppressed in future `report` runs."""
    from lapse.baseline import load_baseline, write_baseline

    with open(trace_path, encoding="utf-8") as f:
        trace = trace_from_json(f.read())
    resolve_trace(trace)
    races = detect(trace)
    write_baseline(races, out_path)
    n_unique = len(load_baseline(out_path))
    click.echo(f"Wrote {n_unique} fingerprints to {out_path}")


@cli.command()
@click.argument("trace_path", type=click.Path(exists=True, dir_okay=False), required=False)
@click.option("--demo", "demo_name", default=None,
              help="Built-in demo agent to provoke (instead of a trace).")
@click.option("--seeds", default=DEFAULT_SEEDS, show_default=True, type=int,
              help="Number of seeded interleavings to explore.")
@click.option("--seed", "seed", default=None, type=int,
              help="Reproduce a single failing seed deterministically.")
def provoke(trace_path, demo_name, seeds: int, seed) -> None:
    """Provoke races in a captured TRACE_PATH, or a built-in --demo agent."""
    seed_range = [seed] if seed is not None else range(seeds)

    if trace_path:
        from lapse.model import trace_from_json
        from lapse.provoke import provoke_from_trace

        with open(trace_path, encoding="utf-8") as f:
            trace = trace_from_json(f.read())
        result = provoke_from_trace(trace, seeds=seed_range)
        if _echo_provoke_block(result, f"lapse replay {trace_path} --seed {{seed}}"):
            raise SystemExit(EXIT_RACE_FOUND)
        click.echo(f"No races provoked across {result.runs} interleavings.")
        return

    from lapse.provoke import provoke as run_provoke
    from lapse.provoke.demo import DEMOS

    demo_name = demo_name or "lost-update"
    if demo_name not in DEMOS:
        raise click.BadParameter(f"unknown demo {demo_name!r}; choices: {sorted(DEMOS)}")
    spec = DEMOS[demo_name]()
    result = run_provoke(
        branch_factory=spec.branch_factory, transactions=spec.transactions,
        initial_state=spec.initial_state, resource_id=spec.resource_id,
        n_branches=spec.n_branches, seeds=seed_range,
    )
    if _echo_provoke_block(result, f"lapse provoke --demo {demo_name} --seed {{seed}}"):
        raise SystemExit(EXIT_RACE_FOUND)
    click.echo(f"No races provoked across {result.runs} interleavings.")


def _echo_provoke_block(result, reproduce_hint: str) -> bool:
    """Print a provoked-race block. Returns True if a race was provoked."""
    from lapse.provoke.engine import preemptions

    mv = result.minimal_violation
    if mv is None:
        return False
    race = mv.races[0]
    click.echo("=" * 50)
    click.echo(f"RACE DETECTED: {race.anomaly.value}  (PROVOKED)")
    click.echo(f"Resource:  {race.resource_id}")
    click.echo(f"Conflicting calls: {race.event_a_id}  <->  {race.event_b_id}")
    click.echo(f"Observed state: {mv.observed_state}  (no serial order explains this)")
    click.echo(f"Minimal interleaving: {preemptions(mv.signature)} preemption(s), "
               f"schedule={mv.schedule}")
    click.echo(f"Detection probability: {result.detection_probability:.0%} "
               f"of {result.runs} interleavings")
    repro = reproduce_hint.replace("{seed}", str(mv.seed))
    click.echo(f"Reproduce:  {repro}  (deterministic; failing seed={mv.seed})")
    click.echo("=" * 50)
    return True


@cli.command()
@click.argument("trace_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--seed", default=0, show_default=True, type=int,
              help="Pinned seed to reproduce a specific provoked schedule.")
@click.option("--minimize", is_flag=True, default=False,
              help="Reduce the provoked race to its 1-minimal witness.")
def replay(trace_path: str, seed: int, minimize: bool) -> None:
    """Reproduce a provoked race from TRACE_PATH at a pinned --seed, deterministically."""
    from lapse.determinism import deterministic
    from lapse.model import trace_from_json
    from lapse.provoke import provoke_from_trace

    with open(trace_path, encoding="utf-8") as f:
        trace = trace_from_json(f.read())
    with deterministic(seed):
        result = provoke_from_trace(trace, seeds=[seed])
    if _echo_provoke_block(result, f"lapse replay {trace_path} --seed {seed}"):
        if minimize:
            from lapse.provoke.minimize import minimize_from_trace
            from lapse.report import render_minimal
            click.echo(render_minimal(minimize_from_trace(trace, seed=seed)))
        raise SystemExit(EXIT_RACE_FOUND)
    click.echo(f"No race at seed {seed}.")
    if minimize:
        from lapse.provoke.minimize import minimize_from_trace
        from lapse.report import render_minimal
        click.echo(render_minimal(minimize_from_trace(trace, seed=seed)))


@cli.command()
@click.argument("agent_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--provoke/--no-provoke", "do_provoke", default=True, show_default=True,
              help="Explore interleavings of the captured run to surface latent races.")
@click.option("--seeds", default=DEFAULT_SEEDS, show_default=True, type=int,
              help="Seeded interleavings to explore when provoking.")
@click.option("--out", type=click.Path(dir_okay=False), default=".lapse/traces/trace.json",
              show_default=True, help="Where to persist the captured trace JSON.")
@click.option("--minimize", is_flag=True, default=False,
              help="Reduce the provoked race to its 1-minimal witness.")
def run(agent_path: str, do_provoke: bool, seeds: int, out: str, minimize: bool) -> None:
    """Run AGENT_PATH under zero-config capture, then detect and provoke races."""
    import os
    import runpy

    from lapse.capture import capture
    from lapse.decorators import footprints_snapshot
    from lapse.model import trace_to_json

    observed = provoked = False
    agent_error = None
    with footprints_snapshot():
        with capture() as handler:
            try:
                runpy.run_path(agent_path, run_name="__main__")
            except SystemExit:
                pass  # the agent script may call exit(); still analyze what was captured
            except BaseException as exc:  # noqa: BLE001 — agent crashed; still analyze capture
                agent_error = exc
        trace = handler.build_trace()
        if not trace.events:
            click.echo(
                "Lapse captured 0 tool calls. `lapse run` installs capture automatically — "
                "ensure your script actually invokes the agent (and has no manual "
                "lapse.capture wrapper).",
                err=True,
            )
        resolve_trace(trace)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(trace_to_json(trace))

        observed_races = detect(trace)
        observed = bool(observed_races)
        click.echo(render_report(observed_races, trace))

        if do_provoke:
            from lapse.provoke import provoke_from_trace

            result = provoke_from_trace(trace, seeds=range(seeds))
            provoked = _echo_provoke_block(result, f"lapse replay {out} --seed {{seed}}")
            if minimize:
                from lapse.provoke.minimize import minimize_from_trace
                from lapse.report import render_minimal
                click.echo(render_minimal(minimize_from_trace(trace)))

    if observed or provoked:
        raise SystemExit(EXIT_RACE_FOUND)
    if agent_error is not None:
        raise agent_error


_DEMO_SOURCE = '''\
"""A tiny offline LangGraph agent that issues two concurrent deposits to ONE
account in a single model turn — a classic lost update. No API key needed.

    lapse run lapse_demo.py
"""
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from lapse.decorators import reads, writes

BALANCES = {1: 100}


@tool
@writes("tool://deposit/{account}")
@reads("tool://deposit/{account}")
def deposit(account: int, amount: int) -> str:
    """Deposit into an account (read-modify-write)."""
    bal = BALANCES.get(account, 0)
    BALANCES[account] = bal + amount
    return f"balance[{account}]={BALANCES[account]}"


def model(state):
    if any(getattr(m, "tool_calls", None) for m in state["messages"]):
        return {"messages": [AIMessage(content="done")]}
    return {"messages": [AIMessage(content="", tool_calls=[
        {"name": "deposit", "args": {"account": 1, "amount": 10}, "id": "d1"},
        {"name": "deposit", "args": {"account": 1, "amount": 20}, "id": "d2"},
    ])]}


def route(state):
    return "tools" if getattr(state["messages"][-1], "tool_calls", None) else END


g = StateGraph(MessagesState)
g.add_node("model", model)
g.add_node("tools", ToolNode([deposit]))
g.add_edge(START, "model")
g.add_conditional_edges("model", route, {"tools": "tools", END: END})
g.add_edge("tools", "model")
app = g.compile()

if __name__ == "__main__":
    app.invoke({"messages": [HumanMessage("deposit 10 and 20 to account 1")]})
'''


@cli.command()
@click.argument("directory", type=click.Path(file_okay=False), default=".")
def init(directory: str) -> None:
    """Scaffold a runnable demo agent (lapse_demo.py) that races in one command."""
    import os

    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "lapse_demo.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(_DEMO_SOURCE)
    click.echo(f"Wrote {path}")
    click.echo(f"Try:  lapse run {path}")


def main() -> None:
    cli()
