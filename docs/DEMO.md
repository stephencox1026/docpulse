# Demo Runbook — executive walkthrough (5 minutes)

Rehearse once with a timer. Speak to a finance / ops lead, not an engineer.

## Setup (before the call)

```bash
cd "/Users/stephencox/Desktop/Cursor Projects/Resume Booster/Project2"
python3 -m venv .venv && make install && make demo
make ui
```

Open **http://localhost:8503** (or the [live Streamlit Cloud demo](https://share.streamlit.io) once deployed). Sidebar should say **Ready for briefing**.

## The script

1. **Frame (20s)**  
   “DocPulse is a daily briefing tool for entertainment finance ops. It reads
   box office reports, flags unusual sales patterns, and tells you what to do
   next — in plain language.”

2. **Overview (45s)**  
   - Skim **What Needs Attention** (Top Issues / Top Actions)  
   - “This is what I’d open before standup.”

3. **One revenue alert (90s)** — Revenue Alerts  
   - Keep **Show Only Items That Need Review** on  
   - Use **Select Row** under the table to open a flagged title  
   - Walk **What We Saw → Why It Was Flagged → What It Might Mean → Recommended Next Step**  
   - Call out peer language: “~N× day median,” not raw model scores  
   - Show the sales chart + one-line takeaway

4. **Action Plan + Day Overview (60s)**  
   - Action Plan: prioritized steps with owner/when under the detail  
   - Day Overview: severity chips on the day’s titles  
   - Optional: **Create briefing file** → open `data/digests/….html`

5. **Trust (30s)** — System Health  
   - “Is the system trustworthy today?” in one sentence  
   - Translate metrics: “When we flag something, we’re right X% of the time.”  
   - Point at holdout precision / recall / F1 from `docs/METRICS.md`

6. **Close (20s)**  
   - Revenue Check tab if they ask how the four agents work  
   - “Same pipeline can email the briefing when SMTP is configured; the HTML
     file always exists for demos.”

## Likely questions

- *Why was this flagged?* Use the detail panel — peer ratio, title history, or dollar-at-risk. Never lead with “score 0.99.”  
- *Do I need an LLM?* No — classical stats + gradient boosting, offline.  
- *Will email arrive every morning?* Only with SMTP + a schedule; the HTML briefing is the reliable artifact.
