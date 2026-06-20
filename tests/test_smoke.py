from __future__ import annotations

from importlib.metadata import version


def test_version_matches_installed_metadata():
    import lapse

    assert lapse.__version__ == version("lapse")
