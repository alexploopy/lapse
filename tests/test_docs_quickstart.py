from __future__ import annotations

from pathlib import Path


def test_readme_quickstart_leads_with_init_run_and_langgraph_extra():
    readme = Path("README.md").read_text()
    assert "lapse init" in readme and "lapse run" in readme
    assert "[langgraph]" in readme           # the LangGraph install extra
    assert "lapse_capture" in readme         # the pytest fixture is mentioned


def test_usage_doc_has_integration_and_ci():
    usage = Path("docs/usage.md").read_text()
    assert "lapse run" in usage and "lapse_capture" in usage and "install()" in usage
    assert "GitHub" in usage or "CI" in usage   # the CI trace recipe
