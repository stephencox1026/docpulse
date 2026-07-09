"""NextStepsPlannerAgent — impact-prioritized actions in plain language."""

from __future__ import annotations

from app.agents.base import AgentContext, AgentItem, AgentResult, BaseAgent
from app.copy import explain_low_confidence_doc, explain_revenue_flag, urgency_plain
from app.db import connect, fetchall_dicts
from app.stats import (
    day_slice,
    impact_score,
    load_daily_frame,
    peer_stats_for_row,
    reconcile_extraction,
    title_trend_for_row,
)


class NextStepsPlannerAgent(BaseAgent):
    name = "next_steps"

    def run(self, ctx: AgentContext) -> AgentResult:
        try:
            with connect(ctx.settings) as conn:
                flags = fetchall_dicts(
                    conn,
                    """
                    SELECT d.id, d.title, d.report_date, d.daily_gross, d.theater_count,
                           d.per_theater_avg, d.distributor, d.rank,
                           p.anomaly_score, p.reason
                    FROM daily_box_office d
                    JOIN predictions p ON p.record_id = d.id
                         AND p.record_type = 'daily_box_office'
                    WHERE p.is_flagged = 1
                    ORDER BY p.anomaly_score DESC
                    LIMIT 20
                    """,
                )
                low_conf = fetchall_dicts(
                    conn,
                    """
                    SELECT d.doc_id, d.doc_type, d.movie_title, d.report_date,
                           MIN(e.confidence) AS min_conf,
                           AVG(e.confidence) AS avg_conf
                    FROM documents d
                    JOIN extractions e ON e.doc_id = d.doc_id
                    GROUP BY d.doc_id
                    HAVING MIN(e.confidence) < 0.7
                    ORDER BY min_conf ASC
                    LIMIT 8
                    """,
                )
                field_rows = fetchall_dicts(
                    conn,
                    """
                    SELECT doc_id, field_name, field_value
                    FROM extractions
                    """,
                )

            by_doc: dict[str, dict[str, str]] = {}
            for fr in field_rows:
                by_doc.setdefault(str(fr["doc_id"]), {})[
                    str(fr["field_name"])
                ] = str(fr["field_value"] or "")

            full = load_daily_frame(ctx.settings)
            scored: list[tuple[float, AgentItem]] = []
            seen_titles: set[str] = set()

            for f in flags:
                title_key = str(f["title"]).lower()
                if title_key in seen_titles:
                    continue
                seen_titles.add(title_key)
                day = day_slice(full, f["report_date"])
                peers = peer_stats_for_row(f, day)
                trend = title_trend_for_row(f, full)
                impact = impact_score(
                    daily_gross=float(f["daily_gross"]),
                    peer_expected_gross=peers.peer_expected_gross,
                    anomaly_score=float(f["anomaly_score"]),
                )
                exp = explain_revenue_flag(
                    title=str(f["title"]),
                    report_date=str(f["report_date"]),
                    daily_gross=float(f["daily_gross"]),
                    theater_count=int(f["theater_count"]),
                    per_theater_avg=float(f["per_theater_avg"] or 0),
                    anomaly_score=float(f["anomaly_score"]),
                    reason=f.get("reason"),
                    median_pta=peers.day_median_pta,
                    peers=peers,
                    trend=trend,
                    impact=impact,
                )
                scored.append(
                    (
                        impact.impact,
                        AgentItem(
                            kind="next_step",
                            severity=exp.severity,
                            priority=0,
                            action=exp.recommended_next_step,
                            owner_role="Revenue Ops",
                            urgency=exp.urgency,
                            rationale=exp.why_flagged,
                            title=exp.title,
                            body=exp.body,
                            related_title=f["title"],
                            related_record_id=int(f["id"]),
                        ),
                    )
                )

            for d in low_conf:
                fmap = by_doc.get(str(d["doc_id"]), {})
                recon = reconcile_extraction(fmap, ctx.settings)
                msgs = [m.message for m in recon.mismatches] if not recon.matched else None
                exp = explain_low_confidence_doc(
                    doc_id=str(d["doc_id"]),
                    doc_type=str(d.get("doc_type") or "receipt"),
                    movie_title=d.get("movie_title"),
                    min_conf=float(d["min_conf"] or 0),
                    avg_conf=float(d["avg_conf"] or 0),
                    mismatch_messages=msgs,
                    reconcile_summary=recon.summary if recon.matched else None,
                )
                doc_impact = exp.impact + (500_000 if msgs else 0)
                scored.append(
                    (
                        doc_impact,
                        AgentItem(
                            kind="next_step",
                            severity=exp.severity,
                            priority=0,
                            action=exp.recommended_next_step,
                            owner_role="Document Ops",
                            urgency=exp.urgency,
                            rationale=exp.why_flagged,
                            title=exp.title,
                            body=exp.body,
                            related_title=d.get("movie_title"),
                        ),
                    )
                )

            scored.sort(key=lambda t: t[0], reverse=True)
            items: list[AgentItem] = []
            for i, (_impact, item) in enumerate(scored[:8], start=1):
                item.priority = i
                items.append(item)

            items.append(
                AgentItem(
                    kind="next_step",
                    severity="info",
                    priority=len(items) + 1,
                    action=(
                        "Save today’s briefing file and share the top actions "
                        "with your ops lead"
                    ),
                    owner_role="Ops Lead",
                    urgency="today",
                    rationale=(
                        "The briefing lists what needs attention, why, and who should act. "
                        "A file is always saved; email is only if mail is set up."
                    ),
                    title="Share today’s briefing",
                    body=(
                        f"Create the daily briefing for leadership "
                        f"({urgency_plain('today')})."
                    ),
                )
            )

            return AgentResult(
                agent=self.name,
                status="ok",
                summary=f"{len(items)} clear next steps ready",
                items=items,
            )
        except Exception as exc:  # noqa: BLE001
            return AgentResult(
                agent=self.name,
                status="error",
                summary="Action plan could not finish",
                error=str(exc),
            )
