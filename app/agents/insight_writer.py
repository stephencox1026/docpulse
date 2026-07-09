"""InsightWriterAgent — day overview with concentration + WoW moves."""

from __future__ import annotations

from app.agents.base import AgentContext, AgentItem, AgentResult, BaseAgent
from app.db import connect, fetchall_dicts
from app.stats import concentration_for_day, load_daily_frame, sharpest_wow_moves


class InsightWriterAgent(BaseAgent):
    name = "insight_writer"

    def run(self, ctx: AgentContext) -> AgentResult:
        try:
            with connect(ctx.settings) as conn:
                day_rows = fetchall_dicts(
                    conn,
                    """
                    SELECT title, daily_gross, theater_count, per_theater_avg,
                           distributor, rank
                    FROM daily_box_office
                    WHERE report_date = ? AND chart_type = 'daily'
                    ORDER BY daily_gross DESC
                    """,
                    (ctx.run_date,),
                )
                flagged = fetchall_dicts(
                    conn,
                    """
                    SELECT COUNT(*) AS n
                    FROM predictions p
                    JOIN daily_box_office d ON d.id = p.record_id
                         AND p.record_type = 'daily_box_office'
                    WHERE p.is_flagged = 1 AND d.report_date = ?
                    """,
                    (ctx.run_date,),
                )
                docs = fetchall_dicts(
                    conn,
                    """
                    SELECT COUNT(*) AS n FROM documents
                    WHERE report_date = ? OR report_date IS NULL
                    """,
                    (ctx.run_date,),
                )

            items: list[AgentItem] = []
            n_flagged = int(flagged[0]["n"]) if flagged else 0
            n_docs = int(docs[0]["n"]) if docs else 0
            full = load_daily_frame(ctx.settings)

            if day_rows:
                import pandas as pd

                day_df = pd.DataFrame(day_rows)
                conc = concentration_for_day(day_df)
                top = day_rows[0]
                items.append(
                    AgentItem(
                        kind="insight",
                        severity="info",
                        title=f"Top title that day: {top['title']}",
                        body=(
                            f"On {ctx.run_date}, {top['title']} led the chart with "
                            f"${float(top['daily_gross']):,.0f} — about "
                            f"{conc.top_share:.0%} of the sales we tracked across "
                            f"{conc.n_titles} titles. Distributor: {top['distributor']}."
                        ),
                        related_title=top["title"],
                    )
                )
                if conc.band in ("elevated", "high"):
                    sev = "warning" if conc.band == "elevated" else "critical"
                    items.append(
                        AgentItem(
                            kind="insight",
                            severity=sev,
                            title="One title is carrying most of the day",
                            body=(
                                f"{conc.top_title} is about {conc.top_share:.0%} of "
                                f"charted sales (concentration index HHI={conc.hhi:.2f}, "
                                f"{conc.band}). That is fine if the number is right — "
                                f"confirm it before any board or finance update."
                            ),
                            related_title=conc.top_title,
                        )
                    )

                moves = sharpest_wow_moves(full, ctx.run_date, top_n=8)
                if moves:
                    m = moves[0]
                    direction = "rose" if m["wow_pct"] > 0 else "fell"
                    items.append(
                        AgentItem(
                            kind="insight",
                            severity="warning" if abs(m["wow_pct"]) >= 0.4 else "info",
                            title=f"Sharpest week-over-week move: {m['title']}",
                            body=(
                                f"{m['title']} {direction} about "
                                f"{abs(m['wow_pct']):.0%} versus ~7 days earlier "
                                f"(${m['daily_gross']:,.0f} on {ctx.run_date}). "
                                f"Worth a glance if you are briefing on momentum."
                            ),
                            related_title=m["title"],
                        )
                    )

                by_dist: dict[str, float] = {}
                for r in day_rows:
                    d = r["distributor"] or "Unknown"
                    by_dist[d] = by_dist.get(d, 0) + float(r["daily_gross"])
                leader = max(by_dist, key=by_dist.get) if by_dist else "Unknown"
                items.append(
                    AgentItem(
                        kind="insight",
                        severity="info",
                        title=f"Distributor in the lead: {leader}",
                        body=(
                            f"{leader} accounts for about "
                            f"${by_dist.get(leader, 0):,.0f} on {ctx.run_date}. "
                            f"For this briefing date we still have {n_flagged} revenue "
                            f"alerts and {n_docs} documents in scope."
                        ),
                    )
                )
            else:
                items.append(
                    AgentItem(
                        kind="insight",
                        severity="info",
                        title="No daily chart for this date",
                        body=(
                            f"We do not have a daily sales chart for {ctx.run_date}. "
                            f"The pipeline still holds {n_docs} documents in scope and "
                            f"{n_flagged} revenue alerts for this date."
                        ),
                    )
                )

            return AgentResult(
                agent=self.name,
                status="ok",
                summary=f"{len(items)} plain-language takeaways for {ctx.run_date}",
                items=items,
            )
        except Exception as exc:  # noqa: BLE001
            return AgentResult(
                agent=self.name,
                status="error",
                summary="Day overview could not finish",
                error=str(exc),
            )
