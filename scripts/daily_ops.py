"""Daily ops pipeline — cache only, no live BOM scrape.

1. Ensure warehouse/model ready
2. Rescore from existing warehouse predictions (model already trained)
3. Run four agents in parallel
4. Always write HTML digest; optionally SMTP
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.runner import latest_run_date, run_agents  # noqa: E402
from app.anomaly import score_row  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import connect, fetchall_dicts, init_schema, warehouse_ready  # noqa: E402
from app.digest import build_and_maybe_send  # noqa: E402


def rescore_warehouse(settings) -> int:
    """Refresh prediction scores from the trained model — no network."""
    with connect(settings) as conn:
        rows = fetchall_dicts(
            conn,
            """
            SELECT id, title, report_date, daily_gross, theater_count, rank, per_theater_avg
            FROM daily_box_office
            """,
        )
        conn.execute("DELETE FROM predictions")
        n = 0
        for r in rows:
            result = score_row(
                daily_gross=float(r["daily_gross"]),
                theater_count=int(r["theater_count"]),
                rank=int(r["rank"] or 10),
                report_date=str(r["report_date"]),
                settings=settings,
            )
            conn.execute(
                """
                INSERT INTO predictions
                (record_type, record_id, anomaly_score, is_flagged, reason)
                VALUES ('daily_box_office', ?, ?, ?, ?)
                """,
                (
                    int(r["id"]),
                    float(result["anomaly_score"]),
                    int(result["is_flagged"]),
                    result.get("reason"),
                ),
            )
            n += 1
    return n


def run_daily_ops(run_date: str | None = None) -> dict:
    settings = get_settings()
    settings.ensure_dirs()
    init_schema(settings)

    if not warehouse_ready(settings):
        raise RuntimeError("Warehouse empty — run `make demo` first.")
    if not (settings.models_dir / "anomaly_xgb.joblib").exists():
        raise RuntimeError("No anomaly model — run `make demo` first.")

    run_date = run_date or latest_run_date(settings)
    print(f"==> Daily ops for {run_date} (cache only, no live scrape)")

    print("==> Rescoring warehouse predictions...")
    n = rescore_warehouse(settings)
    print(f"    scored {n:,} rows")

    print("==> Running agents in parallel...")
    agent_out = run_agents(settings, run_date=run_date)
    for a in agent_out["agents"]:
        print(f"    {a['agent']:18s} {a['status']:5s}  {a['summary']}")

    print("==> Building digest...")
    digest = build_and_maybe_send(run_date, settings)
    print(f"    html: {digest['html_path']}")
    if digest.get("emailed"):
        print(f"    emailed: {digest.get('to')}")
    else:
        print(f"    emailed: no ({digest.get('reason', 'SMTP not configured')})")

    return {"run_date": run_date, "agents": agent_out, "digest": digest}


def main() -> None:
    out = run_daily_ops()
    print("\nDaily ops complete.")
    print(f"Open digest: {out['digest']['html_path']}")


if __name__ == "__main__":
    main()
