# DocPulse

**Document intelligence as an operated product.** DocPulse extracts structured fields from operational reports, scores unusual patterns, and surfaces a plain-language daily briefing — with **confidence, monitoring, and eval** so silent errors don’t reach the business.

The demo corpus is **box office / entertainment finance**; transfer the same pipeline to invoices, receipts, clinical/ops packets, or any recurring document feed.

Built to run in one command. **`make demo` is fully offline** (cached CSV). Refresh with `make fetch-box-office` (network, opt-in).

> Portfolio #3 (doc AI + monitoring). Companions: [TourMind](https://github.com/stephencox1026/tourmind) (agent ops + HITL), [InsightRAG](https://github.com/stephencox1026/insightrag) (knowledge + SQL).

---

## Live demo

- **App:** [https://stephencox1026-docpulse-uicloud-app-gq8dha.streamlit.app/](https://stephencox1026-docpulse-uicloud-app-gq8dha.streamlit.app/)  
  - Repo: [`stephencox1026/docpulse`](https://github.com/stephencox1026/docpulse)  
  - Main file: `ui/cloud_app.py` (redeploy notes: [docs/SHIP.md](docs/SHIP.md))
- **Demo video (Loom):** _Add link after recording_ — 3–4 min script in [docs/DEMO.md](docs/DEMO.md)

### Screenshots

| Overview | Revenue Alerts |
|----------|----------------|
| ![Overview](docs/screenshots/overview.png) | ![Revenue Alerts](docs/screenshots/revenue-alerts.png) |

| Action Plan | System Health |
|-------------|----------------|
| ![Action Plan](docs/screenshots/action-plan.png) | ![System Health](docs/screenshots/system-health.png) |

---

## What it demonstrates

| Skill | Where |
|-------|-------|
| Document field extraction + confidence scores | `app/extraction.py` |
| Anomaly detection (XGBoost) + monitoring | `app/anomaly.py` |
| Experiment tracking (MLflow) | `app/anomaly.py`, Docker MLflow |
| Ops ingest + CSV cache | `scripts/fetch_box_office.py` |
| Operational warehouse (SQLite / Postgres) | `app/warehouse.py`, `app/db.py` |
| Briefing / digest generation | `app/digest.py`, `app/agents/` |
| FastAPI microservice | `app.api` (`/extract`, `/score`, `/dashboard/*`) |
| Streamlit exec briefing | `ui/streamlit_app.py` |
| Golden-set evaluation | `scripts/evaluate.py`, `docs/METRICS.md` |

Extraction field accuracy (~**83.6%**) is the honest headline. Anomaly holdout scores look strong on a **small synthetic/injected set** — see [docs/METRICS.md](docs/METRICS.md) **Limitations** before quoting 100% P/R.

---

## Quickstart (5 minutes, offline)

```bash
git clone https://github.com/stephencox1026/docpulse.git
cd docpulse
python3 -m venv .venv
make install
make demo          # seed warehouse + generate docs + train model + agents
make ui            # http://localhost:8503
```

Or run the API:

```bash
make api           # http://localhost:8001/docs
curl -s localhost:8001/ready | jq
```

### Streamlit Cloud

1. Connect repo `stephencox1026/docpulse`
2. Main file: **`ui/cloud_app.py`**
3. Uses `requirements.txt` + `packages.txt` (`libgomp1` for XGBoost)
4. First boot seeds the offline demo automatically — no secrets required

### Refresh real Box Office Mojo data (optional)

```bash
make fetch-box-office   # network — writes data/cache/daily_box_office.csv
make demo               # re-seed from new cache
```

### With Docker (Postgres + Redis + MLflow)

```bash
make docker-up
# optional: DOCPULSE_DATABASE_URL=postgresql://docpulse:docpulse@localhost:5433/docpulse
make demo
```

MLflow UI: http://localhost:5001

---

## Architecture

```mermaid
flowchart LR
  fetch["make fetch-box-office"] --> cache[CSV_cache]
  cache --> demo["make demo"]
  demo --> wh[(Warehouse)]
  demo --> docs[Generated_docs]
  demo --> model[XGBoost_MLflow]
  docs --> extract[Extraction]
  wh --> extract
  wh --> model
  extract --> api[FastAPI]
  model --> api
  api --> ui[Streamlit_Dashboard]
```

---

## Dashboard tabs

1. **Overview** — what needs attention (top issues / top actions)
2. **Action Plan** — prioritized next steps with owners and timing
3. **Day Overview** — titles for the briefing date with severity chips
4. **Revenue Alerts** — flagged sales rows, detail panel, trend chart
5. **Revenue Check** — agent-style revenue review
6. **System Health** — trust metrics and recent documents

Walkthrough script: [docs/DEMO.md](docs/DEMO.md). Publish checklist: [docs/SHIP.md](docs/SHIP.md).

---

## Roadmap

See [PROJECT2_PLAN.md](PROJECT2_PLAN.md) for MVP → Quick Wins → Production → Enterprise tiers
(review queue, drift/RCCA, Triton, Kafka → InsightRAG, etc.).

## License

MIT — see [LICENSE](LICENSE).
