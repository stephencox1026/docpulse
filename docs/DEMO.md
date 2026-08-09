# Demo Runbook — DocPulse (3–4 min Loom / live screen)

Speak to a finance / ops lead. Lead with **document intelligence + monitoring**, not “four agents.”

## Setup

```bash
cd Project2   # or docpulse clone
make demo && make ui   # http://localhost:8503
```

Or open the [live Streamlit demo](https://stephencox1026-docpulse-uicloud-app-gq8dha.streamlit.app/).

## Loom outline

| Time | Say / do |
|------|----------|
| 0:00–0:25 | **Frame:** “Recurring ops documents → structured fields → anomaly flags → plain-language briefing. Demo is box office; same idea for invoices or ops packets.” |
| 0:25–1:00 | **Overview** — What Needs Attention |
| 1:00–2:10 | **One revenue alert** — What we saw → why flagged → next step (peer language, not raw score) |
| 2:10–2:50 | **Action plan** + optional HTML briefing |
| 2:50–3:30 | **System Health** — extraction ~84%; holdout anomaly metrics are **demo holdout**, not an SLA |
| 3:30–4:00 | Close: “Operated product: confidence, monitoring, briefing — not a one-off notebook.” |

## After recording

Paste Loom URL into [README.md](../README.md).

## Likely questions

- *Why flagged?* Peer ratio / history / dollar-at-risk — not “score 0.99.”
- *100% P/R?* “Injected holdout — I’d expect messier live precision; we monitor and calibrate.”
- *Need an LLM?* Classical extraction + boosting runs offline for the core path.
