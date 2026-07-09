"""FastAPI service — extract, score, agents, digest, dashboard."""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.agents.runner import latest_run_date, run_agents
from app.anomaly import score_row
from app.config import get_settings
from app.db import connect, fetchall_dicts, init_schema, warehouse_ready
from app.digest import build_and_maybe_send
from app.extraction import extract_from_text

app = FastAPI(
    title="DocPulse",
    description="Document intelligence + anomaly detection for entertainment operations",
    version="0.2.0",
)

_scheduler_started = False


class ScoreRequest(BaseModel):
    daily_gross: float = Field(..., gt=0)
    theater_count: int = Field(..., gt=0)
    rank: int = 10
    report_date: str | None = None
    title: str | None = None


class ExtractTextRequest(BaseModel):
    text: str
    doc_id: str = "adhoc"


class AgentsRunRequest(BaseModel):
    run_date: str | None = None
    agents: list[str] | None = None


class DigestRequest(BaseModel):
    run_date: str | None = None


@app.on_event("startup")
def _startup() -> None:
    settings = get_settings()
    init_schema(settings)
    _maybe_start_scheduler(settings)


def _maybe_start_scheduler(settings) -> None:
    global _scheduler_started
    if not settings.enable_scheduler or _scheduler_started:
        return
    _scheduler_started = True

    def loop() -> None:
        last_run_day: str | None = None
        while True:
            now = datetime.now()
            day = now.strftime("%Y-%m-%d")
            if (
                now.hour == settings.scheduler_hour
                and now.minute == settings.scheduler_minute
                and last_run_day != day
            ):
                try:
                    from scripts.daily_ops import run_daily_ops

                    run_daily_ops()
                    last_run_day = day
                except Exception as exc:  # noqa: BLE001
                    print(f"[scheduler] daily_ops failed: {exc}")
            threading.Event().wait(30)

    t = threading.Thread(target=loop, name="docpulse-daily-scheduler", daemon=True)
    t.start()
    print(
        f"[scheduler] enabled — will run daily_ops around "
        f"{settings.scheduler_hour:02d}:{settings.scheduler_minute:02d} local time"
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, Any]:
    settings = get_settings()
    ready_flag = warehouse_ready(settings)
    model_ok = (settings.models_dir / "anomaly_xgb.joblib").exists()
    return {
        "ready": ready_flag and model_ok,
        "warehouse": ready_flag,
        "model": model_ok,
        "scheduler": settings.enable_scheduler,
    }


@app.post("/extract")
async def extract(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail="MVP accepts text/plain documents (.txt). PDF/image OCR comes in Quick Wins.",
        ) from exc
    result = extract_from_text(text, doc_id=file.filename or "upload")
    return result.as_dict()


@app.post("/extract/text")
def extract_text(body: ExtractTextRequest) -> dict[str, Any]:
    return extract_from_text(body.text, body.doc_id).as_dict()


@app.post("/score")
def score(body: ScoreRequest) -> dict[str, Any]:
    try:
        result = score_row(
            daily_gross=body.daily_gross,
            theater_count=body.theater_count,
            rank=body.rank,
            report_date=body.report_date,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"title": body.title, **result}


@app.post("/agents/run")
def agents_run(body: AgentsRunRequest) -> dict[str, Any]:
    settings = get_settings()
    init_schema(settings)
    try:
        return run_agents(settings, run_date=body.run_date, agents=body.agents)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/agents/runs")
def agents_runs(run_date: str | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    run_date = run_date or latest_run_date(settings)
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT agent_name, run_date, status, summary, error, started_at, finished_at
            FROM agent_runs WHERE run_date = ?
            ORDER BY agent_name
            """,
            (run_date,),
        )


@app.get("/insights")
def get_insights(run_date: str | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    run_date = run_date or _latest_insight_date(settings)
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT id, run_date, agent_name, severity, title, body,
                   related_title, related_record_id
            FROM insights WHERE run_date = ?
            ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, id
            """,
            (run_date,),
        )


@app.get("/next-steps")
def get_next_steps(run_date: str | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    run_date = run_date or _latest_insight_date(settings)
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT id, run_date, priority, action, owner_role, urgency, rationale
            FROM next_steps WHERE run_date = ?
            ORDER BY priority
            """,
            (run_date,),
        )


@app.get("/flags")
def get_flags(run_date: str | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    run_date = run_date or _latest_insight_date(settings)
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT id, run_date, flag_type, severity, title, detail, source_agent, resolved
            FROM daily_flags WHERE run_date = ?
            ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, id
            """,
            (run_date,),
        )


@app.post("/digest/send")
def digest_send(body: DigestRequest) -> dict[str, Any]:
    settings = get_settings()
    run_date = body.run_date or _latest_insight_date(settings)
    return build_and_maybe_send(run_date, settings)


def _latest_insight_date(settings) -> str:
    with connect(settings) as conn:
        rows = fetchall_dicts(
            conn,
            "SELECT run_date FROM agent_runs ORDER BY run_date DESC LIMIT 1",
        )
        if rows:
            return str(rows[0]["run_date"])
    return latest_run_date(settings)


@app.get("/dashboard/kpis")
def dashboard_kpis() -> dict[str, Any]:
    settings = get_settings()
    with connect(settings) as conn:
        docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        flagged = conn.execute(
            "SELECT COUNT(*) FROM predictions WHERE is_flagged = 1"
        ).fetchone()[0]
        avg_conf = conn.execute(
            "SELECT AVG(confidence) FROM extractions"
        ).fetchone()[0]
        metrics = {
            r["metric_name"]: r["metric_value"]
            for r in fetchall_dicts(conn, "SELECT metric_name, metric_value FROM pipeline_metrics")
        }
    return {
        "docs_processed": int(docs or 0),
        "flagged_anomalies": int(flagged or 0),
        "avg_extraction_confidence": float(avg_conf or 0),
        "anomaly_precision": metrics.get("anomaly_precision"),
        "anomaly_recall": metrics.get("anomaly_recall"),
        "anomaly_f1": metrics.get("anomaly_f1"),
        "anomaly_auc": metrics.get("anomaly_auc"),
    }


@app.get("/dashboard/anomalies")
def dashboard_anomalies(limit: int = 50) -> list[dict[str, Any]]:
    settings = get_settings()
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT d.id, d.title, d.report_date, d.daily_gross, d.theater_count,
                   d.per_theater_avg, d.distributor, d.rank,
                   p.anomaly_score, p.is_flagged, p.reason
            FROM daily_box_office d
            JOIN predictions p ON p.record_id = d.id AND p.record_type = 'daily_box_office'
            ORDER BY p.anomaly_score DESC
            LIMIT ?
            """,
            (limit,),
        )


@app.get("/dashboard/trend")
def dashboard_trend(title: str) -> list[dict[str, Any]]:
    settings = get_settings()
    with connect(settings) as conn:
        return fetchall_dicts(
            conn,
            """
            SELECT report_date, daily_gross, theater_count, per_theater_avg, rank
            FROM daily_box_office
            WHERE title = ?
            ORDER BY report_date
            """,
            (title,),
        )


@app.get("/dashboard/documents")
def dashboard_documents(limit: int = 30) -> list[dict[str, Any]]:
    settings = get_settings()
    with connect(settings) as conn:
        docs = fetchall_dicts(
            conn,
            """
            SELECT doc_id, doc_type, file_path, movie_title, report_date
            FROM documents
            ORDER BY doc_id
            LIMIT ?
            """,
            (limit,),
        )
        for doc in docs:
            fields = fetchall_dicts(
                conn,
                """
                SELECT field_name, field_value, confidence
                FROM extractions WHERE doc_id = ?
                ORDER BY field_name
                """,
                (doc["doc_id"],),
            )
            doc["fields"] = fields
        return docs
