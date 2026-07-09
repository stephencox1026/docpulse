"""One-command demo bootstrap — offline, reads CSV cache only."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.runner import run_agents  # noqa: E402
from app.anomaly import train_anomaly_model  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.digest import build_and_maybe_send  # noqa: E402
from app.extraction import extract_and_store, generate_documents  # noqa: E402
from app.warehouse import seed_warehouse  # noqa: E402
from scripts.fetch_box_office import write_seed_fallback  # noqa: E402


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()

    if not settings.box_office_cache.exists():
        print("==> No box office cache found — writing seed fallback...")
        write_seed_fallback(settings.box_office_cache)

    backend = "Postgres" if settings.uses_postgres else "SQLite"
    print(f"==> Seeding warehouse from cache ({backend})...")
    counts = seed_warehouse(settings)
    for k, v in counts.items():
        print(f"    {k:22s} {v:>6,}")

    print("\n==> Generating documents + golden extraction labels...")
    docs = generate_documents(settings)
    for k, v in docs.items():
        print(f"    {k:22s} {v:>6,}")

    print("\n==> Running extraction pipeline...")
    n_fields = extract_and_store(settings)
    print(f"    fields stored: {n_fields:,}")

    print("\n==> Training anomaly model (XGBoost + MLflow)...")
    metrics = train_anomaly_model(settings)
    print(f"    precision={metrics['precision']:.3f}  recall={metrics['recall']:.3f}  "
          f"f1={metrics['f1']:.3f}  auc={metrics['auc']:.3f}")

    print("\n==> Running ops agents (parallel)...")
    agent_out = run_agents(settings)
    for a in agent_out["agents"]:
        print(f"    {a['agent']:18s} {a['status']:5s}  {a['summary']}")

    print("\n==> Building HTML digest...")
    dig = build_and_maybe_send(agent_out["run_date"], settings)
    print(f"    {dig['html_path']}")

    print("\nDemo ready (offline).")
    print("Start the API:  make api   → http://localhost:8001/docs")
    print("Start the UI:   make ui    → http://localhost:8503")
    print("Daily ops:      make daily-ops")


if __name__ == "__main__":
    main()
