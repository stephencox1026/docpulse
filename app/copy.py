"""Plain-language copy for exec-facing UI, agents, and digests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

AGENT_DISPLAY = {
    "extractor": "Document reading",
    "anomaly_analyst": "Revenue check",
    "insight_writer": "Day overview",
    "next_steps": "Action plan",
}

SEVERITY_LABEL = {
    "critical": "Critical",
    "warning": "Review Soon",
    "info": "FYI",
}


def agent_label(name: str) -> str:
    return AGENT_DISPLAY.get(name, name.replace("_", " ").title())


def severity_label(severity: str) -> str:
    return SEVERITY_LABEL.get(severity, severity.title())


def confidence_label(confidence: float) -> str:
    if confidence >= 0.9:
        return "Sure"
    if confidence >= 0.7:
        return "Somewhat sure"
    return "Needs check"


def confidence_score_1_to_5(confidence: float) -> int:
    """Map 0–1 extraction confidence to a 1–5 scale for exec tables."""
    c = max(0.0, min(1.0, float(confidence or 0)))
    return max(1, min(5, round(c * 4) + 1))


def confidence_plain(confidence: float) -> str:
    pct = f"{confidence:.0%}"
    if confidence >= 0.9:
        return f"We are {pct} sure we read this correctly."
    if confidence >= 0.7:
        return (
            f"We are only {pct} sure — worth a quick glance "
            f"before you trust this number."
        )
    return (
        f"We are only {pct} sure we read this field correctly — "
        f"it needs a human check."
    )


def risk_label(score: float) -> str:
    if score >= 0.9:
        return "High Risk"
    if score >= 0.7:
        return "Elevated Risk"
    if score >= 0.45:
        return "Worth A Look"
    return "Low Risk"


def urgency_plain(urgency: str) -> str:
    mapping = {
        "today": "Today",
        "this_week": "This week",
        "later": "When you can",
    }
    return mapping.get(urgency, urgency.replace("_", " ").title())


@dataclass
class FlagExplanation:
    title: str
    what_we_saw: str
    why_flagged: str
    what_it_might_mean: str
    recommended_next_step: str
    severity: str
    risk: str
    body: str  # full narrative for storage / digest
    impact: float = 0.0
    dollar_at_risk: float = 0.0
    urgency: str = "this_week"


def explain_revenue_flag(
    *,
    title: str,
    report_date: str,
    daily_gross: float,
    theater_count: int,
    per_theater_avg: float,
    anomaly_score: float,
    reason: str | None,
    median_pta: float = 0.0,
    peers: Any = None,
    trend: Any = None,
    impact: Any = None,
) -> FlagExplanation:
    from app.stats import (  # noqa: PLC0415
        ImpactScore,
        PeerStats,
        TitleTrend,
        impact_score,
        reason_plain,
    )

    peers = peers if isinstance(peers, PeerStats) else PeerStats(
        day_median_pta=median_pta,
        pta_ratio=(per_theater_avg / median_pta) if median_pta else 0.0,
    )
    trend = trend if isinstance(trend, TitleTrend) else TitleTrend()
    if not isinstance(impact, ImpactScore):
        impact = impact_score(
            daily_gross=daily_gross,
            peer_expected_gross=peers.peer_expected_gross
            or (peers.day_median_pta * theater_count),
            anomaly_score=anomaly_score,
        )

    ratio = peers.pta_ratio or (
        (per_theater_avg / median_pta) if median_pta else 0.0
    )
    severity = "critical" if anomaly_score >= 0.9 or impact.impact >= 2_000_000 else "warning"
    risk = risk_label(anomaly_score)

    what = (
        f"On {report_date}, {title} reported ${daily_gross:,.0f} "
        f"across {theater_count:,} theaters "
        f"(about ${per_theater_avg:,.0f} per theater)."
    )
    if impact.dollar_at_risk > 0:
        what += (
            f" Versus a typical peer day, about "
            f"${impact.dollar_at_risk:,.0f} looks at risk if the number is wrong."
        )

    why_bits: list[str] = []
    if peers.day_median_pta and ratio >= 2:
        z_bit = f" (z≈{peers.pta_z:.1f})" if abs(peers.pta_z) >= 1 else ""
        why_bits.append(
            f"Sales per theater look about {ratio:.1f}× the day median "
            f"(${peers.day_median_pta:,.0f}/theater){z_bit}"
        )
    if trend.n_history >= 3 and abs(trend.title_pta_z) >= 2.5:
        why_bits.append(
            f"that is a spike versus this title’s own recent average "
            f"(z≈{trend.title_pta_z:.1f} over {trend.n_history} prior days)"
        )
    if trend.wow_pct is not None and abs(trend.wow_pct) >= 0.5:
        direction = "up" if trend.wow_pct > 0 else "down"
        why_bits.append(
            f"week-over-week sales are {direction} {abs(trend.wow_pct):.0%}"
        )
    if why_bits:
        why = "; ".join(why_bits) + "."
    else:
        why = (
            f"{reason_plain(reason)}. "
            f"Marked {risk.lower()} by the revenue model."
        )

    meaning = (
        "This could be a reporting or data-entry issue (wrong theater count "
        "or gross), a one-day breakout that is real, or a timing mismatch "
        "between sources. Treat it as “verify before you brief leadership,” "
        "not as proven fraud."
    )

    next_step = (
        f"Have Revenue Ops confirm the gross and theater count for {title} "
        f"on {report_date} with the distributor or box-office source."
    )

    body = (
        f"What we saw: {what}\n\n"
        f"Why it was flagged: {why}\n\n"
        f"What it might mean: {meaning}\n\n"
        f"Recommended next step: {next_step}"
    )

    return FlagExplanation(
        title=f"Needs review: {title}",
        what_we_saw=what,
        why_flagged=why,
        what_it_might_mean=meaning,
        recommended_next_step=next_step,
        severity=severity,
        risk=risk,
        body=body,
        impact=impact.impact,
        dollar_at_risk=impact.dollar_at_risk,
        urgency=impact.urgency,
    )


def explain_low_confidence_doc(
    *,
    doc_id: str,
    doc_type: str,
    movie_title: str | None,
    min_conf: float,
    avg_conf: float,
    reconcile_summary: str | None = None,
    mismatch_messages: list[str] | None = None,
) -> FlagExplanation:
    movie = movie_title or "this document"
    kind = "box office report" if doc_type == "report" else "ticket receipt"
    what = (
        f"We read {kind} “{doc_id}” for {movie}. "
        f"The least-certain field is only {min_conf:.0%} sure "
        f"(average across fields: {avg_conf:.0%})."
    )
    if mismatch_messages:
        what += " Cross-check vs warehouse: " + "; ".join(mismatch_messages) + "."
    elif reconcile_summary:
        what += f" {reconcile_summary}"

    why = confidence_plain(min_conf)
    if mismatch_messages:
        why = (
            "The extracted numbers disagree with the warehouse chart. "
            + why
        )
    meaning = (
        "A wrong amount, date, or title here can flow into revenue reports. "
        "Better to correct it once than brief leadership on a bad number."
    )
    next_step = (
        f"Have Document Ops open {doc_id}, confirm the highlighted fields, "
        f"and save the correction."
    )
    body = (
        f"What we saw: {what}\n\n"
        f"Why it was flagged: {why}\n\n"
        f"What it might mean: {meaning}\n\n"
        f"Recommended next step: {next_step}"
    )
    severity = "critical" if min_conf < 0.5 or mismatch_messages else "warning"
    if mismatch_messages:
        severity = "critical"
    return FlagExplanation(
        title=f"Double-check document: {doc_id}",
        what_we_saw=what,
        why_flagged=why,
        what_it_might_mean=meaning,
        recommended_next_step=next_step,
        severity=severity,
        risk=risk_label(1.0 - min_conf),
        body=body,
        impact=(1.0 - min_conf) * 100_000,
        dollar_at_risk=0.0,
        urgency="today" if mismatch_messages or min_conf < 0.5 else "this_week",
    )


def explain_reconcile_mismatch(
    *,
    doc_id: str,
    doc_type: str,
    movie_title: str | None,
    mismatch_messages: list[str],
    min_conf: float = 0.5,
    avg_conf: float = 0.5,
) -> FlagExplanation:
    return explain_low_confidence_doc(
        doc_id=doc_id,
        doc_type=doc_type,
        movie_title=movie_title,
        min_conf=min_conf,
        avg_conf=avg_conf,
        mismatch_messages=mismatch_messages,
    )


def health_trust_summary(
    precision: float | None, recall: float | None, f1: float | None
) -> dict[str, str]:
    p = precision or 0.0
    r = recall or 0.0
    f = f1 or 0.0
    if p >= 0.9 and r >= 0.9:
        verdict = "Ready for daily ops"
        tone = "good"
        why = (
            f"On the holdout test, alerts were right {p:.0%} of the time "
            f"and the model caught {r:.0%} of known bad cases."
        )
    elif p >= 0.8 and r >= 0.5:
        verdict = "Usable — verify critical alerts"
        tone = "good"
        why = (
            f"Alerts are usually right ({p:.0%}), but the model only caught "
            f"{r:.0%} of known bad cases — treat the queue as a starting point, "
            f"not a complete list."
        )
    elif p >= 0.6 or f >= 0.5:
        verdict = "Caution — confirm before briefing"
        tone = "caution"
        why = (
            f"Holdout results are mixed: {p:.0%} of alerts were real issues, "
            f"and {r:.0%} of known bad cases were caught. Double-check anything "
            f"critical before a leadership update."
        )
    else:
        verdict = "Not ready for leadership use"
        tone = "bad"
        why = (
            "Holdout results show too many misses or false alarms. "
            "Have an analyst review outputs before any leadership brief."
        )

    precision_plain = (
        f"When DocPulse raised an alert on the test set, it was correct "
        f"{p:.0%} of the time."
    )

    if r >= 0.95:
        recall_plain = (
            f"Of the known bad cases we planted in the test set, the model "
            f"caught {r:.0%}."
        )
    else:
        recall_plain = (
            f"Of the known bad cases we planted in the test set, the model "
            f"caught {r:.0%} — the rest would still need a human look."
        )

    return {
        "verdict": verdict,
        "tone": tone,
        "why": why,
        "precision_label": "Alert accuracy",
        "precision_plain": precision_plain,
        "recall_label": "Issues caught",
        "recall_plain": recall_plain,
        "f1_label": "Overall score",
        "f1_plain": f"Combined score of accuracy and coverage: {f:.0%}.",
    }


def overview_headline(
    n_revenue_flags: int, n_doc_flags: int, run_date: str
) -> str:
    parts = []
    if n_revenue_flags:
        parts.append(
            f"{n_revenue_flags} revenue item"
            f"{'s' if n_revenue_flags != 1 else ''} need review"
        )
    else:
        parts.append("No revenue alerts")
    if n_doc_flags:
        parts.append(
            f"{n_doc_flags} document"
            f"{'s' if n_doc_flags != 1 else ''} need a second look"
        )
    else:
        parts.append("documents look clear")
    return f"{run_date}: " + " · ".join(parts)


def chart_takeaway(title: str, points: list[dict[str, Any]]) -> str:
    if not points:
        return f"No daily sales history on file for {title}."
    grosses = [float(p["daily_gross"]) for p in points]
    first, last = grosses[0], grosses[-1]
    peak = max(grosses)
    if last < first * 0.5:
        return (
            f"{title} daily sales have cooled sharply from the open "
            f"(peak ${peak:,.0f})."
        )
    if last > first * 1.2:
        return f"{title} daily sales are still climbing versus the first day on file."
    return (
        f"{title} shows a typical run pattern so far "
        f"(peak day ${peak:,.0f})."
    )


def format_money(n: float) -> str:
    return f"${n:,.0f}"
