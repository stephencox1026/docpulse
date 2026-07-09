.PHONY: help install docker-up docker-down fetch-box-office demo agents-run daily-ops api ui eval test lint clean

PY := .venv/bin/python
PIP := .venv/bin/pip

help:
	@echo "DocPulse commands:"
	@echo "  make install            Install Python deps into .venv"
	@echo "  make docker-up          Start Postgres + Redis + MLflow (Docker)"
	@echo "  make docker-down        Stop Docker stack"
	@echo "  make fetch-box-office   Scrape Box Office Mojo → data/cache (network)"
	@echo "  make demo               Seed warehouse + docs + model + agents + digest"
	@echo "  make agents-run         Run four ops agents in parallel (offline)"
	@echo "  make daily-ops          Rescore + agents + HTML digest (+ optional SMTP)"
	@echo "  make api                Run FastAPI on :8001"
	@echo "  make ui                 Run Streamlit dashboard on :8503"
	@echo "  make eval               Run golden-set evaluation → docs/METRICS.md"
	@echo "  make test               Run pytest"
	@echo "  make lint               Run ruff"

install:
	$(PIP) install -r requirements-dev.txt

docker-up:
	docker compose up -d
	@echo "Waiting for Postgres..."
	@until docker compose exec -T postgres pg_isready -U docpulse -d docpulse >/dev/null 2>&1; do sleep 1; done
	@echo "Postgres ready. MLflow: http://localhost:5001"

docker-down:
	docker compose down

fetch-box-office:
	$(PY) -m scripts.fetch_box_office

demo:
	MLFLOW_ALLOW_FILE_STORE=true $(PY) -m scripts.build_demo

agents-run:
	$(PY) -m scripts.run_agents

daily-ops:
	$(PY) -m scripts.daily_ops

api:
	.venv/bin/uvicorn app.api:app --reload --port 8001

ui:
	.venv/bin/streamlit run ui/streamlit_app.py --server.port 8503

eval:
	$(PY) -m scripts.evaluate

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check app scripts ui tests

clean:
	rm -rf data/docs data/warehouse.db data/models/*.joblib data/models/*.json data/digests mlruns .pytest_cache .ruff_cache
	@mkdir -p data/models data/digests
	@touch data/models/.gitkeep
