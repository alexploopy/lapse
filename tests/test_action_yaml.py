from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_action_yml_exists_and_is_composite():
    text = (ROOT / "action.yml").read_text()
    assert "using: composite" in text or 'using: "composite"' in text
    assert "lapse report" in text
    assert "--format sarif" in text
    assert "upload-sarif" in text
    assert "inputs:" in text and "trace" in text


def test_example_workflow_exists():
    wf = (ROOT / ".github" / "workflows" / "example-lapse.yml").read_text()
    assert "uses: ./" in wf  # references the local composite action
