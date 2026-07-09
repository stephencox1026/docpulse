"""Streamlit Cloud entrypoint.

Seeds the offline demo (warehouse + model + agents) on first boot, then loads
the executive briefing dashboard. Local use: prefer `make ui` after `make demo`.

Streamlit Cloud main file: ui/cloud_app.py
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")


def _demo_ready() -> bool:
    from app.config import get_settings
    from app.db import warehouse_ready

    settings = get_settings()
    model = settings.models_dir / "anomaly_xgb.joblib"
    return warehouse_ready(settings) and model.exists()


def ensure_demo() -> None:
    """Seed offline artifacts before any Streamlit UI calls."""
    if _demo_ready():
        return
    print("==> DocPulse first boot — seeding offline demo…", flush=True)
    from scripts.build_demo import main as build_demo

    build_demo()


ensure_demo()

_APP = ROOT / "ui" / "streamlit_app.py"
_spec = importlib.util.spec_from_file_location("docpulse_streamlit_app", _APP)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"Cannot load dashboard from {_APP}")
_mod = importlib.util.module_from_spec(_spec)
sys.modules["docpulse_streamlit_app"] = _mod
_spec.loader.exec_module(_mod)
_mod.main()
