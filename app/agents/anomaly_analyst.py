"""AnomalyAnalystAgent — plain-language revenue flag explanations with stats."""

from __future__ import annotations

from app.agents.base import AgentContext, AgentItem, AgentResult, BaseAgent
from app.copy import explain_revenue_flag
from app.db import connect, fetchall_dicts
from app.stats import (
    day_slice,
    impact_score,
    load_daily_frame,
    peer_stats_for_row,
    title_trend_for_row,
)


class AnomalyAnalystAgent(BaseAgent):
    name = "anomaly_analyst"

    def run(self, ctx: AgentContext) -> AgentResult:
        try:
            with connect(ctx.settings) as conn:
                rows = fetchall_dicts(
                    conn,
                    """
                    SELECT d.id, d.title, d.report_date, d.daily_gross, d.theater_count,
                           d.per_theater_avg, d.distributor, d.rank,
                           p.anomaly_score, p.reason, d.is_injected_anomaly
                    FROM daily_box_office d
                    JOIN predictions p ON p.record_id = d.id
                         AND p.record_type = 'daily_box_office'
                    WHERE p.is_flagged = 1
                      AND d.report_date <= ?
                    ORDER BY
                      CASE WHEN d.report_date = ? THEN 0 ELSE 1 END,
                      p.anomaly_score DESC
                    LIMIT 25
                    """,
                    (ctx.run_date, ctx.run_date),
                )

            full = load_daily_frame(ctx.settings)
            items: list[AgentItem] = []
            for r in rows:
                day = day_slice(full, r["report_date"])
                peers = peer_stats_for_row(r, day)
                trend = title_trend_for_row(r, full)
                impact = impact_score(
                    daily_gross=float(r["daily_gross"]),
                    peer_expected_gross=peers.peer_expected_gross,
                    anomaly_score=float(r["anomaly_score"]),
                )
                exp = explain_revenue_flag(
                    title=str(r["title"]),
                    report_date=str(r["report_date"]),
                    daily_gross=float(r["daily_gross"]),
                    theater_count=int(r["theater_count"]),
                    per_theater_avg=float(r["per_theater_avg"] or 0),
                    anomaly_score=float(r["anomaly_score"]),
                    reason=r.get("reason"),
                    median_pta=peers.day_median_pta,
                    peers=peers,
                    trend=trend,
                    impact=impact,
                )
                same_day = str(r["report_date"]) == str(ctx.run_date)
                title = exp.title if same_day else f"{exp.title} (earlier day)"
                items.append(
                    AgentItem(
                        kind="flag",
                        flag_type="anomaly",
                        severity=exp.severity,
                        title=title,
                        body=exp.body,
                        related_title=r["title"],
                        related_record_id=int(r["id"]),
                    )
                )

            if rows:
                top = rows[0]
                day = day_slice(full, top["report_date"])
                peers = peer_stats_for_row(top, day)
                items.append(
                    AgentItem(
                        kind="insight",
                        severity="warning" if rows else "info",
                        title=f"{len(rows)} revenue alerts need review",
                        body=(
                            f"Highest-priority: {top['title']} on {top['report_date']} "
                            f"(score {float(top['anomaly_score']):.2f}; "
                            f"~{peers.pta_ratio:.1f}× day-median PTA). "
                            f"Open each flag for peer z-scores, title history, "
                            f"and dollar-at-risk."
                        ),
                        related_title=top["title"],
                        related_record_id=int(top["id"]),
                    )
                )
            else:
                items.append(
                    AgentItem(
                        kind="insight",
                        severity="info",
                        title="No revenue alerts",
                        body=(
                            f"Nothing unusual showed up in ticket-sales reporting "
                            f"through {ctx.run_date}. No follow-up needed on revenue alerts."
                        ),
                    )
                )

            n = len(rows)
            summary = (
                f"{n} revenue alert{'s' if n != 1 else ''} explained with peer stats"
            )
            return AgentResult(
                agent=self.name,
                status="ok",
                summary=summary,
                items=items,
            )
        except Exception as exc:  # noqa: BLE001
            return AgentResult(
                agent=self.name,
                status="error",
                summary="Revenue check could not finish",
                error=str(exc),
            )
