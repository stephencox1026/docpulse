"""Unit tests for classical stats helpers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app.config import Settings
from app.db import init_schema
from app.stats import (
    concentration_for_day,
    impact_score,
    peer_stats_for_row,
    reconcile_extraction,
    robust_z,
    title_trend_for_row,
)
from app.warehouse import seed_warehouse
from scripts.fetch_box_office import write_seed_fallback


@pytest.fixture()
def seeded(tmp_path: Path) -> Settings:
    cache = tmp_path / "cache" / "daily_box_office.csv"
    write_seed_fallback(cache)
    settings = Settings(
        data_dir=tmp_path,
        cache_dir=tmp_path / "cache",
        docs_dir=tmp_path / "docs",
        models_dir=tmp_path / "models",
        digests_dir=tmp_path / "digests",
        db_path=tmp_path / "warehouse.db",
        box_office_cache=cache,
        mlflow_tracking_uri=str(tmp_path / "mlruns"),
    )
    settings.ensure_dirs()
    init_schema(settings)
    seed_warehouse(settings)
    return settings


def test_robust_z_outlier():
    peers = [100.0, 110.0, 95.0, 105.0, 102.0]
    assert abs(robust_z(100.0, peers)) < 1.0
    assert robust_z(500.0, peers) > 3.0


def test_peer_and_title_stats(seeded: Settings):
    from app.stats import load_daily_frame

    full = load_daily_frame(seeded)
    assert not full.empty
    row = full.iloc[0]
    day = full[full["report_date"] == row["report_date"]]
    peers = peer_stats_for_row(row, day)
    assert peers.day_median_pta >= 0
    trend = title_trend_for_row(row, full)
    assert trend.n_history >= 0


def test_enrich_features_loo_columns(seeded: Settings):
    from app.stats import enrich_features, load_daily_frame

    full = load_daily_frame(seeded)
    feat = enrich_features(full)
    for col in ("gross_vs_rank1", "pta_vs_peer_loo", "gross_z_day_loo"):
        assert col in feat.columns
        assert feat[col].notna().all()


def test_concentration_bands():
    df = pd.DataFrame(
        {
            "title": ["A", "B", "C"],
            "daily_gross": [900, 50, 50],
        }
    )
    conc = concentration_for_day(df)
    assert conc.top_title == "A"
    assert conc.top_share >= 0.8
    assert conc.band == "high"


def test_impact_urgency_bands():
    high = impact_score(
        daily_gross=10_000_000,
        peer_expected_gross=500_000,
        anomaly_score=0.95,
    )
    assert high.urgency == "today"
    assert high.impact > high.dollar_at_risk * 0.9
    low = impact_score(
        daily_gross=100_000,
        peer_expected_gross=90_000,
        anomaly_score=0.4,
    )
    assert low.urgency == "later"


def test_reconcile_match_and_mismatch(seeded: Settings):
    from app.stats import load_daily_frame

    full = load_daily_frame(seeded)
    row = full.iloc[0]
    title = str(row["title"])
    date = str(pd.Timestamp(row["report_date"]).date())
    ok = reconcile_extraction(
        {
            "movie_title": title,
            "report_date": date,
            "daily_gross": str(int(row["daily_gross"])),
            "theater_count": str(int(row["theater_count"])),
        },
        seeded,
    )
    assert ok.matched
    assert not ok.mismatches

    bad = reconcile_extraction(
        {
            "movie_title": title,
            "report_date": date,
            "daily_gross": str(int(float(row["daily_gross"]) * 3)),
            "theater_count": str(int(row["theater_count"])),
        },
        seeded,
    )
    assert not bad.matched
    assert any(m.field_name == "daily_gross" for m in bad.mismatches)
