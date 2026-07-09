"""Warehouse seeding from Box Office Mojo CSV cache."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import Settings, get_settings
from app.db import connect, init_schema

THEATERS = [
    "AMC Lincoln Square 13",
    "Regal Union Square",
    "Alamo Drafthouse Downtown",
    "Landmark Theatres Westwood",
    "Cinemark Century City",
    "IPIC Theaters Pasadena",
    "ArcLight Sherman Oaks",
    "Harkins Tempe Marketplace",
]

PAYMENT_METHODS = ["visa", "mastercard", "amex", "cash", "apple_pay"]


def load_box_office_cache(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing box office cache at {path}. "
            "Run `make fetch-box-office` first, or ensure the committed CSV is present."
        )
    df = pd.read_csv(path)
    required = {
        "report_date",
        "title",
        "daily_gross",
        "theater_count",
        "distributor",
        "rank",
        "chart_type",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Cache CSV missing columns: {sorted(missing)}")
    df["report_date"] = pd.to_datetime(df["report_date"]).dt.strftime("%Y-%m-%d")
    df["daily_gross"] = pd.to_numeric(df["daily_gross"], errors="coerce").fillna(0)
    df["theater_count"] = (
        pd.to_numeric(df["theater_count"], errors="coerce").fillna(0).astype(int)
    )
    df["rank"] = pd.to_numeric(df["rank"], errors="coerce").fillna(0).astype(int)
    df["per_theater_avg"] = df.apply(
        lambda r: (r["daily_gross"] / r["theater_count"]) if r["theater_count"] else 0.0,
        axis=1,
    )
    return df


def _apply_anomaly_kind(
    out: pd.DataFrame, i: int, kind: str, rng: random.Random
) -> None:
    if kind == "spike":
        out.at[i, "daily_gross"] = float(out.at[i, "daily_gross"]) * rng.uniform(
            4.0, 8.0
        )
    elif kind == "theater_drop":
        out.at[i, "theater_count"] = max(1, int(out.at[i, "theater_count"] * 0.05))
    else:
        out.at[i, "daily_gross"] = float(out.at[i, "theater_count"]) * rng.uniform(
            8000, 15000
        )
    out.at[i, "per_theater_avg"] = float(out.at[i, "daily_gross"]) / max(
        1, int(out.at[i, "theater_count"])
    )
    out.at[i, "is_injected_anomaly"] = 1


def inject_anomalies(df: pd.DataFrame, rate: float, seed: int = 42) -> pd.DataFrame:
    """Mark a fraction of rows as injected anomalies and distort features."""
    out = df.copy()
    out["daily_gross"] = out["daily_gross"].astype(float)
    out["theater_count"] = out["theater_count"].astype(int)
    out["per_theater_avg"] = out["per_theater_avg"].astype(float)
    out["is_injected_anomaly"] = 0
    if out.empty or rate <= 0:
        return out

    rng = random.Random(seed)
    n = max(1, int(len(out) * rate))
    idxs = rng.sample(range(len(out)), min(n, len(out)))
    for i in idxs:
        kind = rng.choice(["spike", "theater_drop", "impossible_pta"])
        _apply_anomaly_kind(out, i, kind, rng)

    # Guarantee at least one blockbuster-scale spike (rank 1–3) so the model
    # learns that top titles can still be anomalous — not just mid-chart noise.
    leaders = [
        i
        for i in range(len(out))
        if int(out.at[i, "rank"] or 99) <= 3 and int(out.at[i, "is_injected_anomaly"]) == 0
    ]
    if leaders:
        i = rng.choice(leaders)
        _apply_anomaly_kind(out, i, "spike", rng)
    return out


def _clear_tables(conn: Any) -> None:
    for table in (
        "predictions",
        "extractions",
        "documents",
        "transactions",
        "daily_box_office",
        "movies",
        "pipeline_metrics",
    ):
        conn.execute(f"DELETE FROM {table}")


def seed_warehouse(settings: Settings | None = None) -> dict[str, int]:
    settings = settings or get_settings()
    settings.ensure_dirs()
    init_schema(settings)

    df = load_box_office_cache(settings.box_office_cache)
    df = inject_anomalies(df, settings.anomaly_inject_rate)

    movies = (
        df.groupby("title", as_index=False)
        .agg(distributor=("distributor", "first"))
        .sort_values("title")
    )

    with connect(settings) as conn:
        _clear_tables(conn)

        for _, row in movies.iterrows():
            conn.execute(
                "INSERT OR IGNORE INTO movies (title, distributor) VALUES (?, ?)",
                (row["title"], row["distributor"]),
            )

        for _, row in df.iterrows():
            conn.execute(
                """
                INSERT OR REPLACE INTO daily_box_office
                (title, report_date, daily_gross, theater_count, distributor,
                 rank, per_theater_avg, chart_type, is_injected_anomaly)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["title"],
                    row["report_date"],
                    float(row["daily_gross"]),
                    int(row["theater_count"]),
                    row["distributor"],
                    int(row["rank"]),
                    float(row["per_theater_avg"]),
                    row.get("chart_type", "daily"),
                    int(row["is_injected_anomaly"]),
                ),
            )

        txn_count = _seed_transactions(conn, df)

    return {
        "movies": len(movies),
        "daily_box_office": len(df),
        "transactions": txn_count,
        "injected_anomalies": int(df["is_injected_anomaly"].sum()),
    }


def _seed_transactions(conn: Any, df: pd.DataFrame, per_day: int = 8) -> int:
    """Synthetic theater ticket sales seeded from real BOM titles/dates."""
    rng = random.Random(7)
    count = 0
    sample = df.sample(n=min(len(df), 200), random_state=7) if len(df) > 200 else df
    for _, row in sample.iterrows():
        for _ in range(per_day):
            seats = rng.randint(1, 4)
            amount = round(seats * rng.uniform(12.5, 22.0), 2)
            hour = rng.randint(10, 22)
            minute = rng.choice([0, 15, 30, 45])
            ts = f"{row['report_date']}T{hour:02d}:{minute:02d}:00"
            conn.execute(
                """
                INSERT INTO transactions
                (theater, movie_title, txn_timestamp, amount, seats, payment_method)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    rng.choice(THEATERS),
                    row["title"],
                    ts,
                    amount,
                    seats,
                    rng.choice(PAYMENT_METHODS),
                ),
            )
            count += 1
    return count


def box_office_frame(settings: Settings | None = None) -> pd.DataFrame:
    settings = settings or get_settings()
    with connect(settings) as conn:
        return pd.read_sql_query(
            """
            SELECT id, title, report_date, daily_gross, theater_count, distributor,
                   rank, per_theater_avg, chart_type, is_injected_anomaly
            FROM daily_box_office
            ORDER BY report_date, rank
            """,
            conn,
        )


def recent_dates(settings: Settings | None = None, limit: int = 14) -> list[str]:
    settings = settings or get_settings()
    with connect(settings) as conn:
        cur = conn.execute(
            """
            SELECT DISTINCT report_date FROM daily_box_office
            ORDER BY report_date DESC LIMIT ?
            """,
            (limit,),
        )
        return [r[0] for r in cur.fetchall()]
