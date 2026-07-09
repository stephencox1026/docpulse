"""Anomaly detection on daily box office features — gradient boosting + MLflow.

Prefers XGBoost when the native lib loads (needs libomp on macOS). Falls back to
sklearn HistGradientBoostingClassifier so `make demo` always works offline.

Features include peer ratios, robust z-scores, title history, and calendar signals
from app.stats.enrich_features.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
from sklearn.model_selection import train_test_split

from app.config import Settings, get_settings
from app.db import connect
from app.stats import (
    day_slice,
    enrich_features,
    peer_stats_for_row,
    pick_reason_code,
    reason_plain,
    title_trend_for_row,
)
from app.warehouse import box_office_frame

FEATURE_COLS = [
    "daily_gross",
    "theater_count",
    "per_theater_avg",
    "rank",
    "day_of_week",
    "log_gross",
    "log_pta",
    "pta_vs_day_median",
    "pta_z_day",
    "gross_vs_day_median",
    "title_pta_z",
    "dow_gross_z",
    "is_weekend",
    "distributor_code",
    "log_rank",
    "gross_vs_rank1",
    "pta_vs_peer_loo",
    "gross_z_day_loo",
]


def _build_model(y_train: pd.Series):
    """Return (model, backend_name). Prefer XGBoost; fall back to sklearn."""
    pos = max(1, int(y_train.sum()))
    neg = max(1, int(len(y_train) - pos))
    # Slightly overweight positives so rare blockbuster spikes aren't drowned out
    pos_weight = (neg / pos) * 1.75
    try:
        from xgboost import XGBClassifier  # noqa: PLC0415

        model = XGBClassifier(
            n_estimators=120,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            min_child_weight=1,
            scale_pos_weight=pos_weight,
            eval_metric="logloss",
            random_state=42,
        )
        # Force native lib load early so we can fall back cleanly
        _ = model.get_params()
        return model, "xgboost"
    except Exception as exc:  # noqa: BLE001
        print(f"    (xgboost unavailable: {exc.__class__.__name__} — using sklearn HGB)")
        model = HistGradientBoostingClassifier(
            max_depth=5,
            learning_rate=0.08,
            max_iter=120,
            random_state=42,
            class_weight="balanced",
        )
        return model, "sklearn_hist_gb"


def _choose_threshold(
    y_true: np.ndarray | pd.Series,
    proba: np.ndarray,
    default: float = 0.7,
    min_precision: float = 0.90,
) -> float:
    """Pick a threshold that maximizes recall under a precision floor.

    Falls back to best F1 if no threshold meets the precision constraint.
    Grid includes low scores so soft positives (e.g. blockbuster spikes) aren't
    cut off by an arbitrary 0.15 floor.
    """
    y = np.asarray(y_true).astype(int)
    candidates = np.unique(
        np.concatenate(
            [
                np.linspace(0.03, 0.90, 30),
                np.quantile(proba, np.linspace(0.55, 0.995, 25)),
            ]
        )
    )
    best_thr = float(default)
    best_key: tuple[float, float, float] = (-1.0, -1.0, -1.0)
    best_f1_thr = float(default)
    best_f1 = -1.0
    for thr in candidates:
        pred = (proba >= thr).astype(int)
        precision, recall, f1, _ = precision_recall_fscore_support(
            y, pred, average="binary", zero_division=0
        )
        precision_f, recall_f, f1_f = float(precision), float(recall), float(f1)
        if f1_f > best_f1:
            best_f1 = f1_f
            best_f1_thr = float(thr)
        if precision_f < min_precision and int(pred.sum()) > 0:
            continue
        # Prefer higher recall, then F1, then lower threshold (more sensitive)
        key = (recall_f, f1_f, -float(thr))
        if key > best_key:
            best_key = key
            best_thr = float(thr)
    if best_key[0] < 0:
        return best_f1_thr
    return best_thr


def _engineer(df: pd.DataFrame) -> pd.DataFrame:
    return enrich_features(df)


def train_anomaly_model(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    settings.ensure_dirs()
    df = box_office_frame(settings)
    if df.empty:
        raise RuntimeError("No box office data to train on")

    feat = _engineer(df)
    X = feat[FEATURE_COLS].fillna(0)
    y = feat["label"]

    stratify = y if y.nunique() > 1 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=stratify
    )

    model, backend = _build_model(y_train)
    model.fit(X_train, y_train)

    proba = model.predict_proba(X_test)[:, 1]
    settings_threshold = _choose_threshold(
        y_test, proba, default=settings.anomaly_threshold, min_precision=0.90
    )

    pred = (proba >= settings_threshold).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_test, pred, average="binary", zero_division=0
    )
    try:
        auc = float(roc_auc_score(y_test, proba)) if y_test.nunique() > 1 else 0.0
    except ValueError:
        auc = 0.0

    metrics = {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "auc": auc,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "n_anomalies": int(y.sum()),
        "threshold": settings_threshold,
        "backend": backend,
    }

    model_path = settings.models_dir / "anomaly_xgb.joblib"
    meta_path = settings.models_dir / "anomaly_meta.json"
    joblib.dump({"model": model, "threshold": settings_threshold}, model_path)
    meta_path.write_text(json.dumps({"features": FEATURE_COLS, **metrics}, indent=2))

    _log_mlflow(settings, metrics, model_path, backend)
    _score_all_and_store(settings, model, feat, settings_threshold)
    _write_golden_anomalies(settings, feat)

    return metrics


def _log_mlflow(
    settings: Settings, metrics: dict[str, Any], model_path: Path, backend: str
) -> None:
    try:
        import os

        os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
        import mlflow

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        mlflow.set_experiment(settings.mlflow_experiment)
        with mlflow.start_run(run_name=f"anomaly-{backend}-stats"):
            mlflow.log_params(
                {
                    "backend": backend,
                    "max_depth": 5,
                    "threshold": metrics["threshold"],
                    "n_features": len(FEATURE_COLS),
                }
            )
            mlflow.log_metrics(
                {
                    "precision": metrics["precision"],
                    "recall": metrics["recall"],
                    "f1": metrics["f1"],
                    "auc": metrics["auc"],
                }
            )
            mlflow.log_artifact(str(model_path))
    except Exception as exc:  # noqa: BLE001
        print(f"    (mlflow logging skipped: {exc})")


def _score_all_and_store(
    settings: Settings, model: Any, feat: pd.DataFrame, threshold: float
) -> None:
    X = feat[FEATURE_COLS].fillna(0)
    scores = model.predict_proba(X)[:, 1]
    meta = json.loads((settings.models_dir / "anomaly_meta.json").read_text())
    daily = feat[feat["chart_type"] == "daily"] if "chart_type" in feat.columns else feat

    with connect(settings) as conn:
        conn.execute("DELETE FROM predictions")
        for pos, (_, row) in enumerate(feat.iterrows()):
            score = float(scores[pos])
            flagged = int(score >= threshold)
            reason = None
            if flagged:
                day = day_slice(daily, row["report_date"])
                peers = peer_stats_for_row(row, day)
                trend = title_trend_for_row(row, daily)
                code = pick_reason_code(row, peers, trend)
                reason = reason_plain(code)
            conn.execute(
                """
                INSERT INTO predictions
                (record_type, record_id, anomaly_score, is_flagged, reason)
                VALUES ('daily_box_office', ?, ?, ?, ?)
                """,
                (int(row["id"]), score, flagged, reason),
            )

        conn.execute("DELETE FROM pipeline_metrics")
        for name, key in [
            ("anomaly_precision", "precision"),
            ("anomaly_recall", "recall"),
            ("anomaly_f1", "f1"),
            ("anomaly_auc", "auc"),
        ]:
            conn.execute(
                "INSERT INTO pipeline_metrics (metric_name, metric_value) VALUES (?, ?)",
                (name, float(meta[key])),
            )


def _write_golden_anomalies(settings: Settings, feat: pd.DataFrame) -> None:
    rows = feat[feat["is_injected_anomaly"] == 1][
        ["id", "title", "report_date", "daily_gross", "theater_count", "per_theater_avg"]
    ].to_dict(orient="records")
    path = settings.data_dir / "golden_anomalies.json"
    path.write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")


def load_model(settings: Settings | None = None) -> tuple[Any, float]:
    settings = settings or get_settings()
    path = settings.models_dir / "anomaly_xgb.joblib"
    if not path.exists():
        raise FileNotFoundError(f"No trained model at {path}. Run `make demo` first.")
    payload = joblib.load(path)
    if isinstance(payload, dict) and "model" in payload:
        return payload["model"], float(payload.get("threshold", settings.anomaly_threshold))
    return payload, settings.anomaly_threshold


def score_row(
    daily_gross: float,
    theater_count: int,
    rank: int = 10,
    report_date: str | None = None,
    distributor: str = "Unknown",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Score a single ad-hoc row; peer features use warehouse day context when available."""
    settings = settings or get_settings()
    model, threshold = load_model(settings)
    pta = daily_gross / theater_count if theater_count else 0.0
    ts = pd.Timestamp(report_date or "2024-07-04")

    # Build a mini frame and enrich against warehouse peers for that day
    wh = box_office_frame(settings)
    stub = pd.DataFrame(
        [
            {
                "id": -1,
                "title": "_adhoc_",
                "report_date": ts.strftime("%Y-%m-%d"),
                "daily_gross": daily_gross,
                "theater_count": theater_count,
                "distributor": distributor,
                "rank": rank,
                "per_theater_avg": pta,
                "chart_type": "daily",
                "is_injected_anomaly": 0,
            }
        ]
    )
    if not wh.empty:
        combined = pd.concat([wh, stub], ignore_index=True)
    else:
        combined = stub
    feat = _engineer(combined)
    row = feat[feat["id"] == -1].iloc[0]
    X = pd.DataFrame([row[FEATURE_COLS].fillna(0)])
    # Align columns if an older model is loaded
    meta_path = settings.models_dir / "anomaly_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        cols = meta.get("features") or FEATURE_COLS
        for c in cols:
            if c not in X.columns:
                X[c] = 0.0
        X = X[cols]

    score = float(model.predict_proba(X)[0, 1])
    flagged = score >= threshold
    reason = None
    if flagged:
        daily = feat[feat["chart_type"] == "daily"]
        day = day_slice(daily, ts)
        peers = peer_stats_for_row(row, day)
        trend = title_trend_for_row(row, daily)
        reason = reason_plain(pick_reason_code(row, peers, trend))
    return {
        "anomaly_score": score,
        "is_flagged": flagged,
        "reason": reason,
        "per_theater_avg": pta,
    }
