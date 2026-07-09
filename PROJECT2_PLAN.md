# Project 2 — DocPulse

**The Document + ML Operations Platform (Entertainment Ops)**

> **One sentence:** A system that reads box office reports and theater receipts, extracts structured revenue data, detects anomalies, and shows leadership how the pipeline is performing.

> **Everyday analogy:** An entertainment finance team where AI reads every daily box office report, flags suspicious revenue patterns, and surfaces KPIs on a dashboard.

This is the second of two connected AI platforms. Project 1 (InsightRAG) lives in `../insightrag`. DocPulse uses real Box Office Mojo data (cached via `boxoffice-api`) and is built to grow into the full MLOps platform.

---

## Datasets (MVP)

| Layer | Dataset | Notes |
|-------|---------|-------|
| Daily box office (primary) | `boxoffice-api` → `data/cache/daily_box_office.csv` | Real BOM daily/weekend data; fetch via `make fetch-box-office`, demo reads cache only |
| Movie metadata | Derived from BOM cache | Title, distributor, theater count |
| Documents | Synthetic receipts + box office reports | Generated from cached BOM rows; golden labels included |
| Anomaly / fraud | Real BOM features + injected eval labels | XGBoost on human-readable fields |
| Eval | `data/golden_extractions.json` + `data/golden_anomalies.json` | Custom golden sets |

### Cache workflow

| Command | Behavior |
|---------|----------|
| `make fetch-box-office` | Scrapes BOM via `boxoffice-api` → writes CSV cache (network, opt-in) |
| `make demo` | Reads CSV only → seeds warehouse + generates docs. **Never scrapes.** |

---

## What it actually does (full vision)

1. **Processes documents at scale** — Spark/Airflow pipelines clean and store data
2. **Extracts information with AI** — names, amounts, dates from receipts/forms
3. **Routes uncertain results to humans** — active-learning review queue
4. **Detects fraud and anomalies** — ensemble ML models on box office / transaction data
5. **Manages the full ML lifecycle** — experiment tracking, model registry, serving, drift monitoring
6. **Diagnoses problems automatically** — when accuracy drops, generates a root-cause report (RCCA)
7. **Shows leadership the trade-offs** — accuracy vs speed vs cost dashboards + executive summary

---

## Components (full build list)

| # | Component | Tier |
|---|-----------|------|
| 17 | Apache Spark | Enterprise |
| 18 | Feast Feature Store | Enterprise |
| 19 | Data Reconciliation Pipeline | Quick Wins |
| 20 | Uncertainty Scoring | **MVP** |
| 21 | Active Learning + Human Review Queue | Quick Wins |
| 22 | Ensemble Models (Classical + Deep) | Production |
| 23 | Triton Multi-Model Serving | Production |
| 24 | Quantization + Distillation | Enterprise |
| 25 | Continuous Retrain on Drift | Production |
| 26 | Evidently Drift Monitoring | Production |
| 27 | RCCA Workflow | Production |
| 28 | A/B Testing (Champion vs Challenger) | Production |
| 29 | Bias / Fairness Evaluation | Enterprise |
| 30 | MCDM Trade-Off Dashboard | Production |
| 31 | Auto-Generated Executive Summary | Production |
| 32 | Reinforcement Learning Scheduling | Enterprise |
| 33 | Celery Async Workers | Production |
| 34 | Kafka Event Bus → InsightRAG | Enterprise |
| 35 | Shared Postgres Warehouse | Enterprise |

---

## Build tiers

**MVP (~2 weeks) — working doc-extraction + anomaly demo**
- Repo & local stack (Docker: Postgres, Redis, MLflow)
- `boxoffice-api` → CSV cache; seed warehouse offline
- Baseline extraction → structured fields with confidence scores
- Baseline anomaly model (XGBoost) tracked in MLflow
- FastAPI service + Streamlit dashboard (upload, anomalies, health)
- **Four independent ops agents** (extractor, anomaly analyst, insight writer, next-steps)
- **Insights & Next Steps tab** + daily flags
- **HTML digest always** (`make daily-ops`); optional SMTP; cron/API scheduler docs

**Quick Wins (+1 week)** — metrics polish, review queue, reconciliation, LLM polish (optional)

**Production (+2 weeks)** — ensemble, drift, RCCA, Triton, Celery, exec summary

**Enterprise (+2–3 weeks)** — Spark, Feast, RL, Kafka → InsightRAG, EKS
