"""Database connection helpers — Postgres or SQLite."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.config import Settings, get_settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE,
    distributor TEXT
);

CREATE TABLE IF NOT EXISTS daily_box_office (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    report_date TEXT NOT NULL,
    daily_gross REAL NOT NULL,
    theater_count INTEGER NOT NULL,
    distributor TEXT,
    rank INTEGER,
    per_theater_avg REAL,
    chart_type TEXT DEFAULT 'daily',
    is_injected_anomaly INTEGER DEFAULT 0,
    UNIQUE(title, report_date, chart_type)
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL UNIQUE,
    doc_type TEXT NOT NULL,
    file_path TEXT NOT NULL,
    movie_title TEXT,
    report_date TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS extractions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    field_value TEXT,
    confidence REAL NOT NULL,
    UNIQUE(doc_id, field_name)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    theater TEXT NOT NULL,
    movie_title TEXT NOT NULL,
    txn_timestamp TEXT NOT NULL,
    amount REAL NOT NULL,
    seats INTEGER NOT NULL,
    payment_method TEXT
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_type TEXT NOT NULL,
    record_id INTEGER NOT NULL,
    anomaly_score REAL NOT NULL,
    is_flagged INTEGER NOT NULL,
    reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pipeline_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL,
    run_date TEXT NOT NULL,
    status TEXT NOT NULL,
    summary TEXT,
    started_at TEXT,
    finished_at TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS insights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    related_title TEXT,
    related_record_id INTEGER
);

CREATE TABLE IF NOT EXISTS next_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    priority INTEGER NOT NULL,
    action TEXT NOT NULL,
    owner_role TEXT NOT NULL,
    urgency TEXT NOT NULL,
    rationale TEXT NOT NULL,
    related_insight_id INTEGER
);

CREATE TABLE IF NOT EXISTS daily_flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    flag_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL,
    source_agent TEXT NOT NULL,
    resolved INTEGER DEFAULT 0
);
"""


def _sqlite_connect(settings: Settings) -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _pg_connect(settings: Settings):
    import psycopg

    return psycopg.connect(settings.database_url)


@contextmanager
def connect(settings: Settings | None = None) -> Iterator[Any]:
    settings = settings or get_settings()
    if settings.uses_postgres:
        conn = _pg_connect(settings)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = _sqlite_connect(settings)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_schema(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    settings.ensure_dirs()
    with connect(settings) as conn:
        if settings.uses_postgres:
            # Postgres: adapt AUTOINCREMENT → SERIAL via simple replacements
            sql = SCHEMA_SQL.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
            conn.execute(sql)  # type: ignore[attr-defined]
        else:
            conn.executescript(SCHEMA_SQL)


def warehouse_ready(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    try:
        with connect(settings) as conn:
            cur = conn.execute("SELECT COUNT(*) AS n FROM daily_box_office")
            row = cur.fetchone()
            n = row["n"] if isinstance(row, sqlite3.Row) else row[0]
            return int(n) > 0
    except Exception:
        return False


def fetchall_dicts(conn: Any, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    cur = conn.execute(sql, params)
    rows = cur.fetchall()
    if not rows:
        return []
    if isinstance(rows[0], sqlite3.Row):
        return [dict(r) for r in rows]
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in rows]
