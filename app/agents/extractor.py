"""ExtractorAgent — document confidence + warehouse reconciliation audit."""

from __future__ import annotations

from app.agents.base import AgentContext, AgentItem, AgentResult, BaseAgent
from app.copy import explain_low_confidence_doc
from app.db import connect, fetchall_dicts
from app.stats import reconcile_extraction


class ExtractorAgent(BaseAgent):
    name = "extractor"

    def run(self, ctx: AgentContext) -> AgentResult:
        try:
            with connect(ctx.settings) as conn:
                docs = fetchall_dicts(
                    conn,
                    """
                    SELECT d.doc_id, d.doc_type, d.movie_title, d.report_date,
                           AVG(e.confidence) AS avg_conf,
                           MIN(e.confidence) AS min_conf,
                           COUNT(e.id) AS n_fields
                    FROM documents d
                    LEFT JOIN extractions e ON e.doc_id = d.doc_id
                    WHERE d.report_date = ? OR d.report_date IS NULL
                    GROUP BY d.doc_id
                    ORDER BY min_conf ASC
                    """,
                    (ctx.run_date,),
                )
                if not docs:
                    docs = fetchall_dicts(
                        conn,
                        """
                        SELECT d.doc_id, d.doc_type, d.movie_title, d.report_date,
                               AVG(e.confidence) AS avg_conf,
                               MIN(e.confidence) AS min_conf,
                               COUNT(e.id) AS n_fields
                        FROM documents d
                        LEFT JOIN extractions e ON e.doc_id = d.doc_id
                        GROUP BY d.doc_id
                        ORDER BY min_conf ASC
                        LIMIT 40
                        """,
                    )
                field_rows = fetchall_dicts(
                    conn,
                    """
                    SELECT doc_id, field_name, field_value, confidence
                    FROM extractions
                    """,
                )

            by_doc: dict[str, dict[str, str]] = {}
            for fr in field_rows:
                by_doc.setdefault(str(fr["doc_id"]), {})[
                    str(fr["field_name"])
                ] = str(fr["field_value"] or "")

            items: list[AgentItem] = []
            flagged_ids: set[str] = set()
            n_mismatch = 0

            # Prefer warehouse mismatches (higher priority)
            for d in docs:
                if d.get("doc_type") != "report":
                    continue
                fmap = by_doc.get(str(d["doc_id"]), {})
                if not fmap:
                    continue
                recon = reconcile_extraction(fmap, ctx.settings)
                if recon.matched or not recon.mismatches:
                    continue
                n_mismatch += 1
                msgs = [m.message for m in recon.mismatches]
                exp = explain_low_confidence_doc(
                    doc_id=str(d["doc_id"]),
                    doc_type=str(d["doc_type"] or "report"),
                    movie_title=d.get("movie_title"),
                    min_conf=float(d["min_conf"] or 0.4),
                    avg_conf=float(d["avg_conf"] or 0.5),
                    mismatch_messages=msgs,
                )
                items.append(
                    AgentItem(
                        kind="flag",
                        flag_type="warehouse_mismatch",
                        severity=exp.severity,
                        title=exp.title,
                        body=exp.body,
                        related_title=d.get("movie_title"),
                    )
                )
                flagged_ids.add(str(d["doc_id"]))

            low = [
                d
                for d in docs
                if (d["min_conf"] or 0) < 0.7
                and (d["n_fields"] or 0) > 0
                and str(d["doc_id"]) not in flagged_ids
            ]
            for d in low[:10]:
                exp = explain_low_confidence_doc(
                    doc_id=str(d["doc_id"]),
                    doc_type=str(d["doc_type"] or "receipt"),
                    movie_title=d.get("movie_title"),
                    min_conf=float(d["min_conf"] or 0),
                    avg_conf=float(d["avg_conf"] or 0),
                )
                items.append(
                    AgentItem(
                        kind="flag",
                        flag_type="low_confidence",
                        severity=exp.severity,
                        title=exp.title,
                        body=exp.body,
                        related_title=d.get("movie_title"),
                    )
                )
                flagged_ids.add(str(d["doc_id"]))

            n_flags = len(flagged_ids)
            avg_all = (
                sum((d["avg_conf"] or 0) for d in docs) / len(docs) if docs else 0.0
            )
            if n_flags:
                snap = (
                    f"We reviewed {len(docs)} documents. Average reading confidence "
                    f"is {avg_all:.0%}. {n_flags} need a human second look"
                    + (
                        f" ({n_mismatch} disagree with the warehouse chart)"
                        if n_mismatch
                        else ""
                    )
                    + " before those numbers go into a leadership brief."
                )
            else:
                snap = (
                    f"We reviewed {len(docs)} documents. Average reading confidence "
                    f"is {avg_all:.0%}. Nothing needs a second look right now."
                )
            items.append(
                AgentItem(
                    kind="insight",
                    severity="warning" if n_flags else "info",
                    title="How sure are we about the documents?",
                    body=snap,
                )
            )

            return AgentResult(
                agent=self.name,
                status="ok",
                summary=(
                    f"{len(docs)} documents checked · "
                    f"{n_flags} need a second look"
                ),
                items=items,
            )
        except Exception as exc:  # noqa: BLE001
            return AgentResult(
                agent=self.name,
                status="error",
                summary="Document reading could not finish",
                error=str(exc),
            )
