from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from html import escape

from evaluation.scorer import ObjectiveScore


@dataclass
class UsabilityReport:
    loc_to_capture: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


@dataclass
class Scorecard:
    objective: ObjectiveScore
    actionability: dict | None = None       # {"mean": float, "n": int, ...}
    judge_calibration: dict | None = None   # {"agreement": float, "n": int}
    usability: UsabilityReport | None = None
    sim: dict | None = None

    def to_dict(self) -> dict:
        return {
            "objective": dataclasses.asdict(self.objective),
            "actionability": self.actionability,
            "judge_calibration": self.judge_calibration,
            "usability": dataclasses.asdict(self.usability) if self.usability else None,
            "sim": self.sim,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def to_markdown(self) -> str:
        o = self.objective
        lines = [
            "# Lapse Eval Scorecard",
            "",
            "## Objective (where ground truth is known)",
            "",
            "| Metric | Value |",
            "| --- | --- |",
            f"| Precision | {o.precision:.3f} |",
            f"| Recall | {o.recall:.3f} |",
            f"| F1 | {o.f1:.3f} |",
            f"| TP / FP / FN / TN | {o.tp} / {o.fp} / {o.fn} / {o.tn} |",
            f"| Support | {o.support} |",
        ]
        if self.sim:
            lines += ["", "## Sim tier (realistic banking)",
                      f"- F1: {self.sim.get('f1')}  ·  missed_harm: {self.sim.get('missed_harm')}",
                      f"- oracle harm runs: {self.sim.get('oracle_harm_runs')}"]
        if self.actionability:
            lines += ["", "## Report actionability (LLM judge)",
                      f"- Mean score: {self.actionability.get('mean')}  (n={self.actionability.get('n')})"]
        if self.judge_calibration:
            lines += ["", "## Judge calibration (vs. ground truth)",
                      f"- Agreement: {self.judge_calibration.get('agreement')}  (n={self.judge_calibration.get('n')})"]
        return "\n".join(lines) + "\n"

    def to_html(self) -> str:
        o = self.objective
        rows = "".join(
            f"<tr><td>{escape(k)}</td><td>{escape(str(v))}</td></tr>"
            for k, v in [
                ("Precision", f"{o.precision:.3f}"), ("Recall", f"{o.recall:.3f}"),
                ("F1", f"{o.f1:.3f}"), ("FP", o.fp), ("FN", o.fn), ("Support", o.support),
            ]
        )
        extra = ""
        if self.actionability:
            extra += ("<h2>Report actionability (LLM judge)</h2>"
                      f"<p>Mean {escape(str(self.actionability.get('mean')))} "
                      f"(n={escape(str(self.actionability.get('n')))})</p>")
        if self.judge_calibration:
            extra += ("<h2>Judge calibration (vs. ground truth)</h2>"
                      f"<p>Agreement {escape(str(self.judge_calibration.get('agreement')))} "
                      f"(n={escape(str(self.judge_calibration.get('n')))})</p>")
        return (
            "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<title>Lapse Eval Scorecard</title>"
            "<style>body{font:14px/1.5 -apple-system,sans-serif;margin:2rem}"
            "table{border-collapse:collapse}td{border:1px solid #ddd;padding:4px 10px}</style>"
            "</head><body><h1>Lapse Eval Scorecard</h1>"
            f"<table>{rows}</table>{extra}</body></html>\n"
        )
