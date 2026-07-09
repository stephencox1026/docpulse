"""Tests for independent ops agents + digest."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.agents.anomaly_analyst import AnomalyAnalystAgent
from app.agents.base import AgentContext
from app.agents.extractor import ExtractorAgent
from app.agents.insight_writer import InsightWriterAgent
from app.agents.next_steps import NextStepsPlannerAgent
from app.agents.runner import AGENT_REGISTRY, run_agents
from app.anomaly import train_anomaly_model
from app.config import Settings
from app.db import init_schema
from app.digest import build_and_maybe_send, write_digest
from app.extraction import extract_and_store, generate_documents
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
    generate_documents(settings, max_reports=10, max_receipts=5)
    extract_and_store(settings)
    train_anomaly_model(settings)
    return settings


def test_each_agent_returns_ok(seeded: Settings):
    ctx = AgentContext(run_date="2024-07-05", settings=seeded)
    for cls in (
        ExtractorAgent,
        AnomalyAnalystAgent,
        InsightWriterAgent,
        NextStepsPlannerAgent,
    ):
        result = cls().run(ctx)
        assert result.status == "ok", result.error
        assert result.summary


def test_runner_isolates_failure(seeded: Settings, monkeypatch: pytest.MonkeyPatch):
    class Boom(AnomalyAnalystAgent):
        def run(self, ctx):
            raise RuntimeError("boom")

    monkeypatch.setitem(AGENT_REGISTRY, "anomaly_analyst", Boom)
    out = run_agents(seeded, run_date="2024-07-05")
    by_name = {a["agent"]: a for a in out["agents"]}
    assert by_name["anomaly_analyst"]["status"] == "error"
    assert by_name["extractor"]["status"] == "ok"
    assert by_name["insight_writer"]["status"] == "ok"
    assert by_name["next_steps"]["status"] == "ok"
    assert out["ok"] == 3
    assert out["failed"] == 1


def test_digest_always_writes_html(seeded: Settings):
    out = run_agents(seeded, run_date="2024-07-05")
    path = write_digest(out["run_date"], seeded)
    assert path.exists()
    html = path.read_text(encoding="utf-8")
    assert "DocPulse daily briefing" in html
    dig = build_and_maybe_send(out["run_date"], seeded)
    assert dig["emailed"] is False
    assert "html_path" in dig


def test_next_steps_ordered_by_impact(seeded: Settings):

    result = NextStepsPlannerAgent().run(
        AgentContext(run_date="2024-07-05", settings=seeded)
    )
    assert result.status == "ok"
    steps = [i for i in result.items if i.kind == "next_step"]
    assert steps
    # Last step is always the briefing share meta-step
    assert steps[-1].owner_role == "Ops Lead"
    # Priorities are 1..n sequential
    priorities = [s.priority for s in steps]
    assert priorities == list(range(1, len(steps) + 1))


def test_extractor_can_flag_warehouse_mismatch(seeded: Settings):
    """Corrupt one stored extraction and ensure mismatch flag appears."""
    from app.db import connect, fetchall_dicts

    with connect(seeded) as conn:
        rows = fetchall_dicts(
            conn,
            """
            SELECT doc_id, report_date FROM documents
            WHERE doc_type = 'report' AND report_date IS NOT NULL
            LIMIT 1
            """,
        )
        assert rows
        doc_id = rows[0]["doc_id"]
        run_date = str(rows[0]["report_date"])
        conn.execute(
            """
            UPDATE extractions SET field_value = '999999999', confidence = 0.4
            WHERE doc_id = ? AND field_name = 'daily_gross'
            """,
            (doc_id,),
        )

    result = ExtractorAgent().run(
        AgentContext(run_date=run_date, settings=seeded)
    )
    assert result.status == "ok"
    mismatch_flags = [
        i for i in result.items if i.flag_type == "warehouse_mismatch"
    ]
    assert mismatch_flags
    body = mismatch_flags[0].body.lower()
    assert "warehouse" in body or "vs" in body or "Δ" in mismatch_flags[0].body

def test_anomaly_analyst_no_duplicate_insight_bodies(seeded: Settings):
    result = AnomalyAnalystAgent().run(
        AgentContext(run_date="2024-07-05", settings=seeded)
    )
    assert result.status == "ok"
    flags = [i for i in result.items if i.kind == "flag"]
    insights = [i for i in result.items if i.kind == "insight"]
    # One summary insight, not a duplicate body per flag
    assert len(insights) <= 1 or all(
        "revenue alert" in (i.title or "").lower()
        or "no revenue" in (i.title or "").lower()
        for i in insights
    )
    if flags:
        body = flags[0].body.lower()
        assert (
            "×" in flags[0].body
            or "z≈" in flags[0].body
            or "peer" in body
            or "median" in body
            or "what we saw" in body
        )