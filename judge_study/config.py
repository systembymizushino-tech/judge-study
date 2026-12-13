import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Optional .env file (KEY=value lines) in the project root; it is gitignored. Real env vars win.
_env = ROOT / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8-sig").splitlines():
        if "=" in _line and not _line.lstrip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
FIXBENCH_DIR = Path(os.environ.get("FIXBENCH_DIR", ROOT.parent / "fixbench")).resolve()

CANDIDATES = ROOT / "candidates"
DATA = ROOT / "data"
RESULTS = ROOT / "results"
CACHE = ROOT / "cache"

# Model ids change over time: run `python -m judge_study list-models` and set GEMINI_MODEL.
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEN_MODEL = os.environ.get("GEMINI_GEN_MODEL", MODEL)
API_KEY = os.environ.get("GEMINI_API_KEY", "")

# Free tier allows only a few requests per minute: pause between uncached calls.
SECONDS_BETWEEN_CALLS = float(os.environ.get("GEMINI_PAUSE", "6"))

# MOCK=1 replaces Gemini with a fake, so the plumbing can be tested offline. Never report mock numbers.
MOCK = os.environ.get("JUDGE_MOCK") == "1"
