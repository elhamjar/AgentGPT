"""Shorts Studio: branching cartoon shorts, rendered and posted automatically."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / "tokens"


def out_dir() -> Path:
    return Path(os.environ.get("STUDIO_OUTPUT") or ROOT / "output")


def load_env(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader (KEY=VALUE per line). Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
