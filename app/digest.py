"""Daily ops digest — executive briefing tone; HTML always; SMTP optional."""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.copy import agent_label, severity_label, urgency_plain
from app.db import connect, fetchall_dicts


def _rows(settings: Settings, run_date: str) -> dict[str, list[dict[str, Any]]]:
    with connect(settings) as conn:
        return {
            "runs": fetchall_dicts(
                conn,
                """
                SELECT agent_name, status, summary, error, started_at, finished_at
                FROM agent_runs WHERE run_date = ?
                ORDER BY agent_name
                """,
                (run_date,),
            ),
            "flags": fetchall_dicts(
                conn,
                """
                SELECT severity, flag_type, title, detail, source_agent
                FROM daily_flags WHERE run_date = ?
                ORDER BY CASE severity
                    WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, id
                """,
                (run_date,),
            ),
            "insights": fetchall_dicts(
                conn,
                """
                SELECT severity, title, body, agent_name, related_title
                FROM insights WHERE run_date = ?
                ORDER BY CASE severity
                    WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, id
                """,
                (run_date,),
            ),
            "next_steps": fetchall_dicts(
                conn,
                """
                SELECT priority, action, owner_role, urgency, rationale
                FROM next_steps WHERE run_date = ?
                ORDER BY priority
                """,
                (run_date,),
            ),
        }


def _pretty_date(run_date: str) -> str:
    try:
        from datetime import datetime

        return datetime.strptime(run_date, "%Y-%m-%d").strftime("%B %-d, %Y")
    except Exception:  # noqa: BLE001
        return run_date


def build_digest_html(run_date: str, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    data = _rows(settings, run_date)
    pretty = _pretty_date(run_date)

    n_flags = len(data["flags"])
    n_crit = sum(1 for f in data["flags"] if f.get("severity") == "critical")
    lead = (
        f"{n_flags} item{'s' if n_flags != 1 else ''} need attention"
        f" ({n_crit} critical)."
        if n_flags
        else "Nothing urgent — no open flags for this date."
    )

    runs_html = "<ul>" + "".join(
        "<li><b>"
        + escape(agent_label(r["agent_name"]))
        + "</b>: "
        + ("Finished" if r["status"] == "ok" else "Had trouble")
        + " — "
        + escape(r["summary"] or "")
        + (
            f" <i>({escape(r['error'])})</i>"
            if r.get("error")
            else ""
        )
        + "</li>"
        for r in data["runs"]
    ) + ("</ul>" if data["runs"] else "<p>No checks run yet.</p>")

    attention_html = (
        "".join(
            "<div class='card'>"
            f"<div class='chip'>{escape(severity_label(f['severity']))}</div>"
            f"<h3>{escape(f['title'])}</h3>"
            f"<p>{escape(f['detail']).replace(chr(10), '<br/>')}</p>"
            f"<p class='meta'>From: {escape(agent_label(f['source_agent']))}</p>"
            "</div>"
            for f in data["flags"]
        )
        if data["flags"]
        else "<p>No open items.</p>"
    )

    # Day overview: skip anomaly_analyst duplicates already in flags
    overview = [
        i
        for i in data["insights"]
        if i.get("agent_name") != "anomaly_analyst"
    ]
    # Deduplicate titles
    seen: set[str] = set()
    overview_unique = []
    for i in overview:
        if i["title"] in seen:
            continue
        seen.add(i["title"])
        overview_unique.append(i)

    insights_html = (
        "".join(
            "<div class='card'>"
            f"<div class='chip'>{escape(severity_label(i['severity']))}</div>"
            f"<h3>{escape(i['title'])}</h3>"
            f"<p>{escape(i['body']).replace(chr(10), '<br/>')}</p>"
            "</div>"
            for i in overview_unique
        )
        if overview_unique
        else "<p>No overview notes.</p>"
    )

    steps_html = (
        "<ol>"
        + "".join(
            "<li><b>"
            + escape(s["action"])
            + "</b><br/>Owner: "
            + escape(s["owner_role"])
            + " · When: "
            + escape(urgency_plain(s["urgency"]))
            + "<br/><span class='meta'>"
            + escape(s["rationale"])
            + "</span></li>"
            for s in data["next_steps"]
        )
        + "</ol>"
        if data["next_steps"]
        else "<p>No actions listed.</p>"
    )

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>DocPulse daily briefing — {escape(pretty)}</title>
<style>
body {{
  font-family: "DM Sans", -apple-system, Segoe UI, sans-serif;
  max-width: 720px; margin: 2rem auto; color: #1a2b33;
  background: #f4f7f8; padding: 0 1rem 2rem;
}}
h1 {{
  font-family: Georgia, "Source Serif 4", serif;
  font-size: 1.55rem; color: #0f2c35; margin-bottom: 0.25rem;
}}
h2 {{
  font-family: Georgia, serif; font-size: 1.15rem;
  color: #0f2c35; margin-top: 1.75rem;
}}
h3 {{ font-size: 1.02rem; margin: 0.35rem 0; color: #0f2c35; }}
.lead {{
  background: #fff; border-left: 4px solid #1f6f78;
  padding: 0.9rem 1rem; border-radius: 8px; margin: 1rem 0;
}}
.card {{
  background: #fff; border: 1px solid #d5e0e4; border-radius: 10px;
  padding: 0.9rem 1rem; margin: 0.65rem 0;
}}
.chip {{
  display: inline-block; font-size: 0.75rem; font-weight: 700;
  background: #e7f2f4; color: #1f6f78; padding: 0.15rem 0.5rem;
  border-radius: 999px; margin-bottom: 0.35rem;
}}
.meta {{ color: #5d737c; font-size: 0.88rem; }}
li {{ margin: 0.55rem 0; line-height: 1.4; }}
</style></head><body>
<h1>DocPulse daily briefing</h1>
<p class="meta">{escape(pretty)} · Entertainment finance ops</p>
<div class="lead"><b>At a glance.</b> {escape(lead)}</div>
<h2>Checks that ran</h2>
{runs_html}
<h2>What needs attention</h2>
{attention_html}
<h2>Why this matters (day overview)</h2>
{insights_html}
<h2>What to do today</h2>
{steps_html}
<p class="meta">Generated by DocPulse for leadership review.
A copy of this file is always saved; email is optional.</p>
</body></html>
"""


def write_digest(run_date: str, settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    settings.ensure_dirs()
    html = build_digest_html(run_date, settings)
    path = settings.digests_dir / f"{run_date}.html"
    path.write_text(html, encoding="utf-8")
    return path


def send_digest_email(
    run_date: str, html_path: Path, settings: Settings | None = None
) -> dict[str, Any]:
    """Attempt SMTP send. Never raises for missing config — returns emailed=False."""
    settings = settings or get_settings()
    if not settings.smtp_configured:
        return {
            "emailed": False,
            "reason": "SMTP not configured (need smtp_host + digest_to)",
        }

    html = html_path.read_text(encoding="utf-8")
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"DocPulse daily briefing — {_pretty_date(run_date)}"
    msg["From"] = settings.digest_from
    msg["To"] = settings.digest_to or ""
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        host = settings.smtp_host or ""
        with smtplib.SMTP(host, settings.smtp_port, timeout=30) as server:
            server.ehlo()
            try:
                server.starttls()
                server.ehlo()
            except smtplib.SMTPException:
                pass
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(
                settings.digest_from, [settings.digest_to], msg.as_string()
            )
        return {"emailed": True, "to": settings.digest_to}
    except Exception as exc:  # noqa: BLE001
        return {"emailed": False, "reason": str(exc)}


def build_and_maybe_send(
    run_date: str, settings: Settings | None = None
) -> dict[str, Any]:
    settings = settings or get_settings()
    path = write_digest(run_date, settings)
    mail = send_digest_email(run_date, path, settings)
    return {"html_path": str(path), **mail}
