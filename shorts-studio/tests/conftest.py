import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import story as story_mod  # noqa: E402

STORY_PATH = ROOT / "stories" / "gullrock.json"


@pytest.fixture(autouse=True)
def drawn_style(monkeypatch):
    """Tests render the fast 2D style; 3D needs Blender."""
    monkeypatch.setenv("STUDIO_STYLE", "2d")


@pytest.fixture
def story():
    return story_mod.load(STORY_PATH)


@pytest.fixture
def offline(tmp_path, monkeypatch):
    """Dry-run publishers writing into a temp output folder."""
    monkeypatch.setenv("PUBLISH_DRY_RUN", "1")
    monkeypatch.setenv("STUDIO_OUTPUT", str(tmp_path))
    return tmp_path
