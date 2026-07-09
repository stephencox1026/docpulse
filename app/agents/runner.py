"""Parallel agent runner — agents execute independently; one failure does not block others."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from typing import Any

from app.agents.anomaly_analyst import AnomalyAnalystAgent
from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.extractor import ExtractorAgent
from app.agents.insight_writer import InsightWriterAgent
from app.agents.next_steps import NextStepsPlannerAgent
from app.config import Settings, get_settings
from app.db import connect, fetchall_dicts, init_schema

AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    "extractor": ExtractorAgent,
    "anomaly_analyst": AnomalyAnalystAgent,
    "insight_writer": InsightWriterAgent,
    "next_steps": NextStepsPlannerAgent,
}


def latest_run_date(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    with connect(settings) as conn:
        rows = fetchall_dicts(
            conn,
            """
            SELECT report_date FROM daily_box_office
            WHERE chart_type = 'daily'
            ORDER BY report_date DESC LIMIT 1
            """,
        )
        if rows:
            return str(rows[0]["report_date"])
        rows = fetchall_dicts(
            conn,
            "SELECT report_date FROM daily_box_office ORDER BY report_date DESC LIMIT 1",
        )
        if rows:
            return str(rows[0]["report_date"])
    return datetime.now(UTC).strftime("%Y-%m-%d")


def _clear_run_outputs(conn: Any, run_date: str) -> None:
    conn.execute("DELETE FROM insights WHERE run_date = ?", (run_date,))
    conn.execute("DELETE FROM next_steps WHERE run_date = ?", (run_date,))
    conn.execute("DELETE FROM daily_flags WHERE run_date = ?", (run_date,))
    conn.execute("DELETE FROM agent_runs WHERE run_date = ?", (run_date,))


def _persist_result(
    conn: Any, run_date: str, result: AgentResult, started: str, finished: str
) -> None:
    conn.execute(
        """
        INSERT INTO agent_runs
        (agent_name, run_date, status, summary, started_at, finished_at, error)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            result.agent,
            run_date,
            result.status,
            result.summary,
            started,
            finished,
            result.error,
        ),
    )
    for item in result.items:
        if item.kind == "insight":
            conn.execute(
                """
                INSERT INTO insights
                (run_date, agent_name, severity, title, body, related_title, related_record_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_date,
                    result.agent,
                    item.severity,
                    item.title,
                    item.body,
                    item.related_title,
                    item.related_record_id,
                ),
            )
        elif item.kind == "next_step":
            conn.execute(
                """
                INSERT INTO next_steps
                (run_date, priority, action, owner_role, urgency, rationale, related_insight_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_date,
                    int(item.priority or 99),
                    item.action or item.title,
                    item.owner_role or "Ops",
                    item.urgency or "this_week",
                    item.rationale or item.body,
                    None,
                ),
            )
        elif item.kind == "flag":
            conn.execute(
                """
                INSERT INTO daily_flags
                (run_date, flag_type, severity, title, detail, source_agent, resolved)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    run_date,
                    item.flag_type or "pipeline",
                    item.severity,
                    item.title,
                    item.body,
                    result.agent,
                ),
            )


def _run_one(agent_name: str, ctx: AgentContext) -> tuple[str, str, AgentResult]:
    started = datetime.now(UTC).isoformat()
    cls = AGENT_REGISTRY[agent_name]
    result = cls().run(ctx)
    finished = datetime.now(UTC).isoformat()
    return started, finished, result


def run_agents(
    settings: Settings | None = None,
    run_date: str | None = None,
    agents: list[str] | None = None,
) -> dict[str, Any]:
    """Fan out agents in parallel; persist each result independently."""
    settings = settings or get_settings()
    settings.ensure_dirs()
    init_schema(settings)
    run_date = run_date or latest_run_date(settings)
    selected = agents or list(AGENT_REGISTRY.keys())
    for name in selected:
        if name not in AGENT_REGISTRY:
            raise ValueError(f"Unknown agent: {name}")

    ctx = AgentContext(run_date=run_date, settings=settings)
    results: list[AgentResult] = []

    with connect(settings) as conn:
        _clear_run_outputs(conn, run_date)

    # Parallel execution — each agent isolated
    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
        futures = {
            pool.submit(_run_one, name, ctx): name for name in selected
        }
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                started, finished, result = fut.result()
            except Exception as exc:  # noqa: BLE001
                started = finished = datetime.now(UTC).isoformat()
                result = AgentResult(
                    agent=name,
                    status="error",
                    summary=f"{name} crashed",
                    error=str(exc),
                )
            results.append(result)
            with connect(settings) as conn:
                _persist_result(conn, run_date, result, started, finished)

    ok = sum(1 for r in results if r.status == "ok")
    return {
        "run_date": run_date,
        "agents": [
            {
                "agent": r.agent,
                "status": r.status,
                "summary": r.summary,
                "error": r.error,
                "n_items": len(r.items),
            }
            for r in sorted(results, key=lambda x: x.agent)
        ],
        "ok": ok,
        "failed": len(results) - ok,
    }
