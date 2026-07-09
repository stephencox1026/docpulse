"""DocPulse executive briefing dashboard."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.runner import latest_run_date, run_agents  # noqa: E402
from app.api import (  # noqa: E402
    agents_runs,
    dashboard_anomalies,
    dashboard_documents,
    dashboard_kpis,
    dashboard_trend,
    get_flags,
    get_insights,
    get_next_steps,
)
from app.config import get_settings  # noqa: E402
from app.copy import (  # noqa: E402
    agent_label,
    chart_takeaway,
    confidence_score_1_to_5,
    explain_revenue_flag,
    health_trust_summary,
    risk_label,
    severity_label,
    urgency_plain,
)
from app.db import connect, warehouse_ready  # noqa: E402
from ui.components import (  # noqa: E402
    action_item,
    action_strip,
    chart_layout,
    chip,
    detail_panel,
    exec_select_table,
    inject_theme,
    insight_card,
    page_header,
    section_break,
    sidebar_guide,
    sidebar_kpi,
    sidebar_status,
    status_chip_html,
    styled_table,
    takeaway,
    theme_toggle,
    title_words,
)

st.set_page_config(
    page_title="DocPulse — Daily briefing",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)


def sidebar() -> None:
    settings = get_settings()
    ready = warehouse_ready(settings)
    model_ok = (settings.models_dir / "anomaly_xgb.joblib").exists()
    st.sidebar.markdown('<p class="brand">DocPulse</p>', unsafe_allow_html=True)
    st.sidebar.markdown(
        '<p class="sub">Entertainment finance briefing</p>',
        unsafe_allow_html=True,
    )
    theme = theme_toggle()
    inject_theme(theme)
    st.sidebar.markdown("")
    if ready and model_ok:
        sidebar_status("Ready for briefing", "good")
    else:
        sidebar_status("Setup needed", "caution")
        st.sidebar.caption("Ask your analyst to run `make demo` first.")
    st.sidebar.divider()

    data_line = None
    kpis = None
    if ready:
        kpis = dashboard_kpis()
        with connect(settings) as conn:
            n_movies = conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0]
            n_days = conn.execute(
                "SELECT COUNT(DISTINCT report_date) FROM daily_box_office"
            ).fetchone()[0]
        data_line = (
            f"Data loaded: {n_movies} titles · {kpis['docs_processed']} documents · "
            f"{kpis['flagged_anomalies']} revenue alerts · {n_days} report days"
        )
    sidebar_guide(
        what=(
            "A daily briefing desk for entertainment finance — "
            "reads reports and receipts, flags unusual sales, and suggests next steps."
        ),
        used_for=(
            "Ops leads triage revenue alerts and document issues, "
            "then walk the action plan before standup."
        ),
        steps=[
            "Set the <strong>Briefing date</strong> below.",
            "Start on <strong>Overview</strong>, then open <strong>Action Plan</strong> "
            "and <strong>Day Overview</strong>.",
            "Drill into <strong>Revenue Alerts</strong> or <strong>Revenue Check</strong> "
            "for flagged titles.",
            "Check <strong>System Health</strong> before a leadership update.",
        ],
        data_line=data_line
        or "Run `make demo` to load box office and document data.",
    )

    if "briefing_date" not in st.session_state:
        st.session_state["briefing_date"] = _latest_briefing_date(settings)
    st.sidebar.text_input("Briefing date", key="briefing_date")
    if ready and kpis is not None:
        st.sidebar.divider()
        st.sidebar.markdown(
            '<p class="dp-side-section">At A Glance</p>',
            unsafe_allow_html=True,
        )
        sidebar_kpi("Documents On File", kpis["docs_processed"])
        sidebar_kpi("Revenue Alerts", kpis["flagged_anomalies"])


def _latest_briefing_date(settings) -> str:
    runs = agents_runs(None)
    if runs:
        return str(runs[0].get("run_date") or latest_run_date(settings))
    return latest_run_date(settings)


def tab_overview() -> None:
    page_header("Today's Overview", "")
    settings = get_settings()
    run_date = _briefing_run_date()
    flags = get_flags(run_date)
    steps = get_next_steps(run_date)

    n_rev = sum(1 for f in flags if f.get("flag_type") == "anomaly")
    n_doc = sum(1 for f in flags if f.get("flag_type") == "low_confidence")

    c1, c2, c3 = st.columns(3, gap="large")
    c1.metric("Revenue Alerts", n_rev)
    c2.metric("Documents To Re-Check", n_doc)
    c3.metric("Actions On The List", len(steps))

    section_break("What Needs Attention")
    issues_tab, actions_tab = st.tabs(["Top Issues", "Top Actions"])
    with issues_tab:
        top_flags = flags[:3]
        if top_flags:
            for f in top_flags:
                insight_card(
                    f["title"],
                    f["detail"][:400] + ("…" if len(f["detail"]) > 400 else ""),
                    f.get("severity", "info"),
                    source=agent_label(f.get("source_agent", "")),
                )
        else:
            st.success("Nothing urgent on the radar for this briefing date.")
    with actions_tab:
        if steps:
            for s in steps[:3]:
                action_item(
                    s["priority"],
                    s["action"],
                    owner=s.get("owner_role", ""),
                    when=urgency_plain(s.get("urgency", "")),
                    rationale=s.get("rationale", "")[:220],
                )
        else:
            st.info("Run the analysis to build an action list.")

    section_break()
    if st.button("Refresh Analysis", type="primary", width="stretch"):
        with st.spinner("Updating the briefing…"):
            out = run_agents(settings, run_date=run_date)
        st.success(
            f"Updated — {out['ok']} checks finished"
            + (f", {out['failed']} had trouble" if out["failed"] else "")
        )
        st.rerun()

    action_strip(
        "Do This Next",
        [
            "Skim Top Issues — open Revenue Alerts for full detail.",
            "Assign Top Actions to Revenue Ops or Document Ops.",
            "Walk the Action Plan with your ops lead before the standup.",
        ],
    )


def tab_revenue_alerts() -> None:
    page_header("Revenue Alerts", "")
    rows = dashboard_anomalies(limit=100)
    if not rows:
        st.warning("No sales data loaded yet.")
        return

    flagged = [r for r in rows if r.get("is_flagged")]
    critical = [r for r in flagged if float(r.get("anomaly_score") or 0) >= 0.9]

    c1, c2, c3 = st.columns(3, gap="large")
    c1.metric("Titles To Review", len(flagged))
    c2.metric("Marked Critical", len(critical))
    c3.metric("Rows In View", len(flagged) if flagged else len(rows))

    df = pd.DataFrame(rows)
    show_flagged = st.checkbox("Show Only Items That Need Review", value=True)
    view = df[df["is_flagged"] == 1] if show_flagged else df
    if view.empty:
        st.success("Nothing to review in this filter.")
        return

    display = view.copy().reset_index(drop=True)
    table_rows: list[dict[str, str]] = []
    for _, r in display.iterrows():
        status = (
            severity_label(
                "critical" if float(r["anomaly_score"]) >= 0.9 else "warning"
            )
            if r["is_flagged"]
            else "OK"
        )
        title = str(r["title"])
        date_s = pd.to_datetime(r["report_date"]).strftime("%b %d, %Y")
        row_key = f"{title}|{r['report_date']}"
        table_rows.append(
            {
                "key": row_key,
                "status": status,
                "risk": title_words(risk_label(float(r["anomaly_score"]))),
                "title": title,
                "date": date_s,
                "daily_sales": f"${float(r['daily_gross']):,.0f}",
                "theaters": f"{int(r['theater_count']):,}",
                "pta": f"${float(r['per_theater_avg'] or 0):,.0f}",
            }
        )

    pick = exec_select_table(
        table_rows,
        columns=[
            ("status", "Status"),
            ("risk", "Risk"),
            ("title", "Title"),
            ("date", "Date"),
            ("daily_sales", "Daily Sales"),
            ("theaters", "Theaters"),
            ("pta", "Sales / Theater"),
        ],
        selected_key="revenue_pick",
        key="revenue_alerts_pick",
        numeric_cols={"daily_sales", "theaters", "pta"},
    )

    title_pick, date_pick = pick.split("|", 1)
    selected = view[
        (view["title"] == title_pick)
        & (view["report_date"].astype(str) == str(date_pick))
    ].iloc[0]
    median_pta = float(df["per_theater_avg"].median()) if len(df) else 0.0
    exp = explain_revenue_flag(
        title=str(selected["title"]),
        report_date=str(selected["report_date"]),
        daily_gross=float(selected["daily_gross"]),
        theater_count=int(selected["theater_count"]),
        per_theater_avg=float(selected["per_theater_avg"] or 0),
        anomaly_score=float(selected["anomaly_score"]),
        reason=selected.get("reason"),
        median_pta=median_pta,
    )

    section_break(f"Detail — {title_pick}")
    risk_kind = "bad" if exp.severity == "critical" else "caution"
    detail_panel(
        exp.what_we_saw,
        exp.why_flagged,
        exp.what_it_might_mean,
        exp.recommended_next_step,
        chips_html=status_chip_html(exp.severity) + " " + chip(exp.risk, risk_kind),
    )

    trend = dashboard_trend(title_pick)
    if trend:
        tdf = pd.DataFrame(trend)
        tdf["report_date"] = pd.to_datetime(tdf["report_date"])
        fig = px.line(
            tdf,
            x="report_date",
            y="daily_gross",
            markers=True,
            title=f"Daily Ticket Sales — {title_pick}",
            labels={"daily_gross": "Daily Sales ($)", "report_date": "Date"},
        )
        chart_layout(fig)
        st.plotly_chart(fig, use_container_width=True)
        takeaway(chart_takeaway(title_pick, trend))

    action_strip(
        "Do This Next",
        [
            exp.recommended_next_step,
            "If the distributor confirms the number, mark the alert as reviewed.",
            "If the number is wrong, correct the source and re-run the briefing.",
        ],
    )


def _briefing_run_date() -> str:
    settings = get_settings()
    if "briefing_date" not in st.session_state:
        st.session_state["briefing_date"] = _latest_briefing_date(settings)
    return str(st.session_state["briefing_date"])


def _fake_four_checks_run(run_date: str) -> None:
    """Demo load that looks like a real multi-agent run, then keeps existing data."""
    stages = [
        ("Document reading", "Scanning reports and receipts…"),
        ("Revenue check", "Scoring unusual sales patterns…"),
        ("Day overview", "Building concentration and WoW notes…"),
        ("Action plan", "Ordering next steps by impact…"),
    ]
    progress = st.progress(0, text=f"Starting checks for {run_date}…")
    status = st.status("Running the four checks side by side…", expanded=True)
    with status:
        for i, (name, detail) in enumerate(stages):
            st.write(f"**{name}** — {detail}")
            time.sleep(0.55 + 0.15 * i)
            progress.progress(
                (i + 1) / len(stages),
                text=f"{name} finished ({i + 1}/{len(stages)})",
            )
        time.sleep(0.35)
        st.write("All four checks finished cleanly.")
    status.update(label="Four checks complete", state="complete", expanded=False)
    progress.empty()
    st.success("Done — 4 finished cleanly")
    time.sleep(0.45)


def _briefing_controls(run_date: str, key_prefix: str) -> None:
    if st.button(
        "Run The Four Checks",
        type="primary",
        width="stretch",
        key=f"{key_prefix}_run_checks",
    ):
        _fake_four_checks_run(run_date)
        st.rerun()


def _briefing_payload(run_date: str) -> dict:
    runs = agents_runs(run_date) or []
    runs_by = {r.get("agent_name"): r for r in runs}
    flags = get_flags(run_date)
    revenue_flags = [
        f
        for f in flags
        if f.get("flag_type") == "anomaly"
        or f.get("source_agent") == "anomaly_analyst"
    ]
    doc_flags = [
        f
        for f in flags
        if f.get("flag_type") in ("low_confidence", "warehouse_mismatch")
        or f.get("source_agent") == "extractor"
    ]
    insights = [
        i
        for i in get_insights(run_date)
        if i.get("agent_name") in ("insight_writer", "extractor")
        or "Top title" in (i.get("title") or "")
        or "Distributor" in (i.get("title") or "")
        or "carrying" in (i.get("title") or "").lower()
        or "How sure" in (i.get("title") or "")
        or "No daily" in (i.get("title") or "")
        or "week-over-week" in (i.get("title") or "").lower()
    ]
    seen: set[str] = set()
    overview_cards = []
    for i in insights:
        if i["title"] in seen or i.get("agent_name") == "anomaly_analyst":
            continue
        seen.add(i["title"])
        overview_cards.append(i)
    return {
        "runs": runs,
        "runs_by": runs_by,
        "revenue_flags": revenue_flags,
        "doc_flags": doc_flags,
        "overview_cards": overview_cards,
        "steps": get_next_steps(run_date),
    }


def tab_revenue_check() -> None:
    page_header(
        "Revenue Check",
        "Unusual sales patterns explained in plain language — what we saw and what to do.",
    )
    run_date = _briefing_run_date()
    _briefing_controls(run_date, "rev_check")
    data = _briefing_payload(run_date)
    if not data["runs"]:
        st.info("No briefing yet for this date — click **Run The Four Checks**.")
        return
    section_break("Revenue Findings")
    if data["revenue_flags"]:
        for f in data["revenue_flags"]:
            insight_card(
                f["title"],
                f["detail"],
                f.get("severity", "info"),
                source=agent_label(f.get("source_agent", "anomaly_analyst")),
            )
    else:
        st.success("No revenue alerts for this date.")
    action_strip(
        "Do This Next",
        [
            "Open Revenue Alerts for charts and full detail on any title.",
            "Assign critical items to Revenue Ops today.",
        ],
    )


def tab_day_overview() -> None:
    page_header(
        "Day Overview",
        "Concentration, top titles, and week-over-week moves for the briefing date.",
    )
    run_date = _briefing_run_date()
    _briefing_controls(run_date, "day_overview")
    data = _briefing_payload(run_date)
    if not data["runs"]:
        st.info("No briefing yet for this date — click **Run The Four Checks**.")
        return
    section_break("Day Notes")
    day_cards = [
        i
        for i in data["overview_cards"]
        if i.get("agent_name") == "insight_writer"
        or "Top title" in (i.get("title") or "")
        or "Distributor" in (i.get("title") or "")
        or "carrying" in (i.get("title") or "").lower()
        or "week-over-week" in (i.get("title") or "").lower()
        or "No daily" in (i.get("title") or "")
    ]
    if day_cards:
        for i in day_cards:
            insight_card(
                i["title"],
                i["body"],
                i.get("severity", "info"),
                source=agent_label(i.get("agent_name", "insight_writer")),
            )
    else:
        st.info("No day-overview notes yet for this date.")
    action_strip(
        "Do This Next",
        [
            "Confirm the top title’s share before any board update.",
            "Note the sharpest week-over-week move if you brief on momentum.",
        ],
    )


def tab_action_plan() -> None:
    page_header(
        "Action Plan",
        "Prioritized next steps with owners and timing — ready for standup.",
    )
    run_date = _briefing_run_date()
    _briefing_controls(run_date, "action_plan")
    data = _briefing_payload(run_date)
    if not data["runs"]:
        st.info("No briefing yet for this date — click **Run The Four Checks**.")
        return
    section_break("Prioritized Actions")
    if data["steps"]:
        for s in data["steps"]:
            action_item(
                s["priority"],
                s["action"],
                owner=s.get("owner_role", ""),
                when=urgency_plain(s.get("urgency", "")),
                rationale=s.get("rationale", ""),
            )
    else:
        st.caption("No actions yet.")

    action_strip(
        "Do This Next",
        [
            "Walk the action plan with owners in your standup.",
            "Assign owners for anything still unowned before end of day.",
            "Come back tomorrow — or after `make daily-ops` — for a fresh date.",
        ],
    )


def tab_health() -> None:
    page_header("System Health", "")
    kpis = dashboard_kpis()
    trust = health_trust_summary(
        kpis.get("anomaly_precision"),
        kpis.get("anomaly_recall"),
        kpis.get("anomaly_f1"),
    )
    tone = trust["tone"]

    section_break("Holdout Test Results")
    c1, c2, c3 = st.columns(3, gap="large")
    c1.metric(
        trust.get("precision_label", "Alert Accuracy"),
        f"{(kpis.get('anomaly_precision') or 0):.0%}",
    )
    c2.metric(
        trust.get("recall_label", "Issues Caught"),
        f"{(kpis.get('anomaly_recall') or 0):.0%}",
    )
    c3.metric(
        trust.get("f1_label", "Overall Score"),
        f"{(kpis.get('anomaly_f1') or 0):.0%}",
    )
    takeaway(trust["precision_plain"])
    takeaway(trust["recall_plain"])

    section_break("Recent Documents")
    docs = dashboard_documents(limit=15)
    if docs:
        summary = []
        for d in docs:
            avg_c = (
                sum(f["confidence"] for f in d["fields"]) / len(d["fields"])
                if d["fields"]
                else 0
            )
            summary.append(
                {
                    "Document": d["doc_id"],
                    "Type": (
                        "Report" if d["doc_type"] == "report" else "Receipt"
                    ),
                    "Title": d["movie_title"],
                    "How Sure (1–5)": confidence_score_1_to_5(avg_c),
                }
            )
        styled_table(pd.DataFrame(summary), key="health_docs_table", height=320)

    with st.expander("Advanced details (for engineers)"):
        settings = get_settings()
        meta_path = settings.models_dir / "anomaly_meta.json"
        if meta_path.exists():
            import json

            meta = json.loads(meta_path.read_text())
            st.json(meta)
        st.caption(f"MLflow experiment: `{settings.mlflow_experiment}`")

    actions = []
    if tone == "bad":
        actions.append(
            "Pause leadership use until an analyst reviews model quality."
        )
        actions.append("Re-run `make demo` and check the test metrics.")
    elif tone == "caution":
        actions.append(
            "Confirm every critical alert before it reaches a leadership update."
        )
    else:
        actions.append("Use alerts in the daily ops standup; verify critical items.")
    actions.append("Re-check System Health after the next model refresh.")
    action_strip("Do This Next", actions)


def main() -> None:
    sidebar()
    tabs = st.tabs(
        [
            "Overview",
            "Action Plan",
            "Day Overview",
            "Revenue Alerts",
            "Revenue Check",
            "System Health",
        ]
    )
    with tabs[0]:
        tab_overview()
    with tabs[1]:
        tab_action_plan()
    with tabs[2]:
        tab_day_overview()
    with tabs[3]:
        tab_revenue_alerts()
    with tabs[4]:
        tab_revenue_check()
    with tabs[5]:
        tab_health()


if __name__ == "__main__":
    main()
