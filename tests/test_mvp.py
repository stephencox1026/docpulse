"""Unit / integration tests for DocPulse MVP."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings
from app.db import init_schema, warehouse_ready
from app.extraction import extract_from_text
from app.warehouse import inject_anomalies, load_box_office_cache, seed_warehouse
from scripts.fetch_box_office import write_seed_fallback


@pytest.fixture()
def tmp_settings(tmp_path: Path) -> Settings:
    cache = tmp_path / "cache" / "daily_box_office.csv"
    write_seed_fallback(cache)
    settings = Settings(
        data_dir=tmp_path,
        cache_dir=tmp_path / "cache",
        docs_dir=tmp_path / "docs",
        models_dir=tmp_path / "models",
        db_path=tmp_path / "warehouse.db",
        box_office_cache=cache,
        mlflow_tracking_uri=str(tmp_path / "mlruns"),
    )
    settings.ensure_dirs()
    return settings


def test_seed_cache_has_required_columns(tmp_settings: Settings):
    df = load_box_office_cache(tmp_settings.box_office_cache)
    assert len(df) >= 20
    assert {"title", "daily_gross", "theater_count", "report_date"} <= set(df.columns)
    assert "Inside Out 2" in set(df["title"])


def test_inject_anomalies(tmp_settings: Settings):
    df = load_box_office_cache(tmp_settings.box_office_cache)
    out = inject_anomalies(df, rate=0.1, seed=1)
    assert out["is_injected_anomaly"].sum() >= 1
    # Guaranteed blockbuster-scale spike among top ranks
    leaders = out[(out["rank"] <= 3) & (out["is_injected_anomaly"] == 1)]
    assert len(leaders) >= 1


def test_choose_threshold_catches_soft_positive():
    from app.anomaly import _choose_threshold

    y = [0, 0, 0, 0, 1, 1]
    # Soft positive at 0.09 would be missed by the old 0.15 floor
    proba = [0.01, 0.02, 0.02, 0.03, 0.09, 0.60]
    thr = _choose_threshold(y, proba, default=0.7, min_precision=0.90)
    assert thr <= 0.09
    pred = [int(p >= thr) for p in proba]
    assert pred == [0, 0, 0, 0, 1, 1]


def test_seed_warehouse(tmp_settings: Settings):
    init_schema(tmp_settings)
    counts = seed_warehouse(tmp_settings)
    assert counts["daily_box_office"] > 0
    assert counts["movies"] > 0
    assert warehouse_ready(tmp_settings)


def test_extract_report():
    text = """================================================
DOMESTIC BOX OFFICE DAILY REPORT
================================================
Report ID: report-0001
Report Date: 2024-07-05
Chart: Daily Top Grossing

Rank: #1
Title: Despicable Me 4
Distributor: Universal
Daily Gross: $28,000,000
Theater Count: 4,032
Per-Theater Average: $6,944
================================================
"""
    result = extract_from_text(text, "report-0001")
    assert result.doc_type == "report"
    fields = {f.field_name: f.field_value for f in result.fields}
    assert fields["movie_title"] == "Despicable Me 4"
    assert fields["daily_gross"] == "28000000"
    assert fields["theater_count"] == "4032"
    assert all(f.confidence >= 0.9 for f in result.fields if f.field_value)


def test_extract_receipt():
    text = """========================================
AMC Lincoln Square 13
TICKET RECEIPT
========================================
Receipt ID: receipt-0001
Date: 2024-07-05
Showtime: 7:40 PM

Movie: Inside Out 2
Seats: 2
Auditorium: 5

Ticket Subtotal: $33
Tax: included
TOTAL: $33.00

Payment: VISA ****4242
========================================
"""
    result = extract_from_text(text, "receipt-0001")
    assert result.doc_type == "receipt"
    fields = {f.field_name: f.field_value for f in result.fields}
    assert fields["movie_title"] == "Inside Out 2"
    assert "33" in fields["total"]


def test_api_health():
    from app.api import health, ready

    assert health()["status"] == "ok"
    result = ready()
    assert "ready" in result
    assert "warehouse" in result
    assert "model" in result
