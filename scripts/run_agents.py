"""Run agents only (no rescore / digest)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.runner import run_agents  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import init_schema  # noqa: E402


def main() -> None:
    settings = get_settings()
    init_schema(settings)
    out = run_agents(settings)
    print(f"run_date={out['run_date']}  ok={out['ok']}  failed={out['failed']}")
    for a in out["agents"]:
        print(f"  {a['agent']:18s} {a['status']:5s}  {a['summary']}")


if __name__ == "__main__":
    main()
