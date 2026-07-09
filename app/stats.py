"""Classical stats helpers for anomaly features, agents, and copy.

Offline, no LLM — peer cohorts, z-scores, concentration, impact, reconciliation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.config import Settings, get_settings
from app.warehouse import box_office_frame


@dataclass
class PeerStats:
    day_median_pta: float = 0.0
    day_mad_pta: float = 0.0
    day_median_gross: float = 0.0
    pta_ratio: float = 0.0
    pta_z: float = 0.0
    gross_ratio: float = 0.0
    distributor_median_pta: float = 0.0
    rank_bucket: str = ""
    rank_bucket_median_pta: float = 0.0
    peer_expected_gross: float = 0.0


@dataclass
class TitleTrend:
    n_history: int = 0
    mean_pta: float = 0.0
    std_pta: float = 0.0
    title_pta_z: float = 0.0
    mean_gross: float = 0.0
    dod_pct: float | None = None
    wow_pct: float | None = None


@dataclass
class ConcentrationStats:
    top_title: str = ""
    top_share: float = 0.0
    hhi: float = 0.0
    n_titles: int = 0
    band: str = "normal"  # normal | elevated | high


@dataclass
class ImpactScore:
    dollar_at_risk: float = 0.0
    anomaly_score: float = 0.0
    impact: float = 0.0
    urgency: str = "this_week"  # today | this_week | later


@dataclass
class FieldMismatch:
    field_name: str
    extracted: str
    warehouse: str
    rel_error: float
    message: str


@dataclass
class ReconcileResult:
    matched: bool = True
    movie_title: str | None = None
    report_date: str | None = None
    warehouse_row: dict[str, Any] | None = None
    mismatches: list[FieldMismatch] = field(default_factory=list)
    summary: str = ""


def _median(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    mid = len(s) // 2
    if len(s) % 2:
        return float(s[mid])
    return float((s[mid - 1] + s[mid]) / 2)


def _mad(vals: list[float], center: float | None = None) -> float:
    if not vals:
        return 0.0
    c = center if center is not None else _median(vals)
    return _median([abs(v - c) for v in vals])


def robust_z(value: float, peers: list[float]) -> float:
    """Median/MAD z-score; falls back to std if MAD is ~0."""
    if len(peers) < 2:
        return 0.0
    med = _median(peers)
    mad = _mad(peers, med)
    if mad > 1e-9:
        return 0.6745 * (value - med) / mad
    std = float(np.std(peers))
    if std < 1e-9:
        return 0.0
    return (value - med) / std


def rank_bucket(rank: int | float | None) -> str:
    r = int(rank or 99)
    if r <= 5:
        return "1-5"
    if r <= 15:
        return "6-15"
    return "16+"


def load_daily_frame(settings: Settings | None = None) -> pd.DataFrame:
    df = box_office_frame(settings)
    if df.empty:
        return df
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"])
    out = out[out["chart_type"] == "daily"].copy()
    return out


def peer_stats_for_row(
    row: dict[str, Any] | pd.Series,
    day_df: pd.DataFrame,
) -> PeerStats:
    """Same-day peer PTA/gross stats for one BOM row."""
    if day_df.empty:
        return PeerStats()

    pta = float(row.get("per_theater_avg") or 0)
    gross = float(row.get("daily_gross") or 0)
    theaters = float(row.get("theater_count") or 0)
    dist = str(row.get("distributor") or "")
    bucket = rank_bucket(row.get("rank"))

    ptas = [float(x) for x in day_df["per_theater_avg"].fillna(0).tolist()]
    grosses = [float(x) for x in day_df["daily_gross"].fillna(0).tolist()]
    day_med_pta = _median(ptas)
    day_mad_pta = _mad(ptas, day_med_pta)
    day_med_gross = _median(grosses)

    dist_df = day_df[day_df["distributor"].astype(str) == dist]
    dist_ptas = [float(x) for x in dist_df["per_theater_avg"].fillna(0).tolist()]
    dist_med = _median(dist_ptas) if dist_ptas else day_med_pta

    bucket_mask = day_df["rank"].map(rank_bucket) == bucket
    bucket_df = day_df[bucket_mask]
    bucket_ptas = [float(x) for x in bucket_df["per_theater_avg"].fillna(0).tolist()]
    bucket_med = _median(bucket_ptas) if bucket_ptas else day_med_pta

    expected_pta = day_med_pta if day_med_pta > 0 else dist_med
    peer_expected_gross = expected_pta * theaters if theaters else day_med_gross

    return PeerStats(
        day_median_pta=day_med_pta,
        day_mad_pta=day_mad_pta,
        day_median_gross=day_med_gross,
        pta_ratio=(pta / day_med_pta) if day_med_pta else 0.0,
        pta_z=robust_z(pta, ptas),
        gross_ratio=(gross / day_med_gross) if day_med_gross else 0.0,
        distributor_median_pta=dist_med,
        rank_bucket=bucket,
        rank_bucket_median_pta=bucket_med,
        peer_expected_gross=peer_expected_gross,
    )


def title_trend_for_row(
    row: dict[str, Any] | pd.Series,
    full_df: pd.DataFrame,
) -> TitleTrend:
    """History for the same title before/on the row date."""
    if full_df.empty:
        return TitleTrend()

    title = str(row.get("title") or "")
    report_date = pd.Timestamp(row.get("report_date"))
    hist = full_df[
        (full_df["title"] == title) & (full_df["report_date"] <= report_date)
    ].sort_values("report_date")
    if hist.empty:
        return TitleTrend()

    pta_now = float(row.get("per_theater_avg") or 0)
    prior = hist.iloc[:-1] if len(hist) > 1 else hist
    ptas = [float(x) for x in prior["per_theater_avg"].fillna(0).tolist()]
    grosses = [float(x) for x in prior["daily_gross"].fillna(0).tolist()]
    n = len(ptas)
    mean_pta = float(np.mean(ptas)) if n else 0.0
    std_pta = float(np.std(ptas)) if n > 1 else 0.0
    mean_gross = float(np.mean(grosses)) if n else 0.0
    title_z = 0.0
    if n >= 3 and std_pta > 1e-9:
        title_z = (pta_now - mean_pta) / std_pta
    elif n >= 2:
        title_z = robust_z(pta_now, ptas)

    dod_pct = None
    wow_pct = None
    if len(hist) >= 2:
        prev = float(hist.iloc[-2]["daily_gross"])
        cur = float(hist.iloc[-1]["daily_gross"])
        if prev > 0:
            dod_pct = (cur - prev) / prev
    if len(hist) >= 2:
        # nearest prior ~7 days back
        target = report_date - pd.Timedelta(7, unit="D")
        earlier = hist[hist["report_date"] <= target]
        if not earlier.empty:
            week_ago = float(earlier.iloc[-1]["daily_gross"])
            cur = float(hist.iloc[-1]["daily_gross"])
            if week_ago > 0:
                wow_pct = (cur - week_ago) / week_ago

    return TitleTrend(
        n_history=n,
        mean_pta=mean_pta,
        std_pta=std_pta,
        title_pta_z=float(title_z),
        mean_gross=mean_gross,
        dod_pct=dod_pct,
        wow_pct=wow_pct,
    )


def concentration_for_day(day_df: pd.DataFrame) -> ConcentrationStats:
    if day_df.empty:
        return ConcentrationStats()
    grosses = day_df["daily_gross"].astype(float).clip(lower=0)
    total = float(grosses.sum())
    if total <= 0:
        return ConcentrationStats(n_titles=len(day_df))
    shares = (grosses / total).tolist()
    hhi = float(sum(s * s for s in shares))
    top_idx = int(grosses.values.argmax())
    top_share = float(shares[top_idx])
    top_title = str(day_df.iloc[top_idx]["title"])
    if top_share >= 0.55 or hhi >= 0.45:
        band = "high"
    elif top_share >= 0.4 or hhi >= 0.28:
        band = "elevated"
    else:
        band = "normal"
    return ConcentrationStats(
        top_title=top_title,
        top_share=top_share,
        hhi=hhi,
        n_titles=len(day_df),
        band=band,
    )


def impact_score(
    *,
    daily_gross: float,
    peer_expected_gross: float,
    anomaly_score: float,
    confidence_gap: float | None = None,
) -> ImpactScore:
    """Dollar-at-risk × model score (or confidence gap for docs)."""
    dollar = abs(float(daily_gross) - float(peer_expected_gross))
    weight = float(anomaly_score)
    if confidence_gap is not None:
        weight = max(weight, float(confidence_gap))
    impact = dollar * weight
    if impact >= 2_000_000 or anomaly_score >= 0.9:
        urgency = "today"
    elif impact >= 250_000 or anomaly_score >= 0.7:
        urgency = "this_week"
    else:
        urgency = "later"
    return ImpactScore(
        dollar_at_risk=dollar,
        anomaly_score=float(anomaly_score),
        impact=impact,
        urgency=urgency,
    )


def day_slice(full_df: pd.DataFrame, report_date: str | pd.Timestamp) -> pd.DataFrame:
    d = pd.Timestamp(report_date).normalize()
    return full_df[full_df["report_date"].dt.normalize() == d].copy()


def enrich_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add peer/history/calendar features used by the anomaly model."""
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"])
    out["day_of_week"] = out["report_date"].dt.dayofweek
    out["is_weekend"] = (out["day_of_week"] >= 5).astype(int)
    out["log_gross"] = np.log1p(out["daily_gross"].astype(float))
    out["log_pta"] = np.log1p(out["per_theater_avg"].astype(float))
    out["log_rank"] = np.log1p(out["rank"].astype(float).clip(lower=0))

    # Factorize distributor for a stable numeric code
    codes, _ = pd.factorize(out["distributor"].fillna("Unknown").astype(str))
    out["distributor_code"] = codes.astype(float)

    out["pta_vs_day_median"] = 1.0
    out["pta_z_day"] = 0.0
    out["gross_vs_day_median"] = 1.0
    out["title_pta_z"] = 0.0
    out["dow_gross_z"] = 0.0
    out["gross_vs_rank1"] = 1.0
    out["pta_vs_peer_loo"] = 1.0
    out["gross_z_day_loo"] = 0.0

    daily = out[out["chart_type"] == "daily"] if "chart_type" in out.columns else out

    for date, group in daily.groupby(daily["report_date"].dt.normalize()):
        idx = group.index
        ptas = group["per_theater_avg"].astype(float).tolist()
        grosses = group["daily_gross"].astype(float).tolist()
        med_pta = _median(ptas)
        med_gross = _median(grosses)
        rank1_gross = max(grosses) if grosses else 0.0
        for i in idx:
            pta = float(out.at[i, "per_theater_avg"] or 0)
            gross = float(out.at[i, "daily_gross"] or 0)
            out.at[i, "pta_vs_day_median"] = (pta / med_pta) if med_pta else 1.0
            # Leave-one-out peer z so a spike doesn't inflate its own baseline
            peer_ptas = [v for j, v in zip(idx, ptas, strict=False) if j != i]
            peer_grosses = [v for j, v in zip(idx, grosses, strict=False) if j != i]
            out.at[i, "pta_z_day"] = robust_z(pta, peer_ptas or ptas)
            out.at[i, "gross_vs_day_median"] = (
                (gross / med_gross) if med_gross else 1.0
            )
            peer_med_pta = _median(peer_ptas) if peer_ptas else med_pta
            out.at[i, "pta_vs_peer_loo"] = (
                (pta / peer_med_pta) if peer_med_pta else 1.0
            )
            out.at[i, "gross_z_day_loo"] = robust_z(gross, peer_grosses or grosses)
            # Ratio to the day's top gross (blockbuster spikes still stand out)
            others_max = max(peer_grosses) if peer_grosses else rank1_gross
            out.at[i, "gross_vs_rank1"] = (
                (gross / others_max) if others_max else 1.0
            )

    # Title history z (prior days only)
    for title, group in daily.groupby("title"):
        g = group.sort_values("report_date")
        for pos, (i, row) in enumerate(g.iterrows()):
            if pos < 3:
                continue
            prior = g.iloc[:pos]["per_theater_avg"].astype(float).tolist()
            out.at[i, "title_pta_z"] = robust_z(
                float(row["per_theater_avg"] or 0), prior
            )

    # Same weekday gross z — leave-one-out so a planted spike isn't in its own pool
    for dow, group in daily.groupby("day_of_week"):
        idxs = list(group.index)
        grosses = group["daily_gross"].astype(float).tolist()
        for pos, i in enumerate(idxs):
            peers = [g for j, g in enumerate(grosses) if j != pos]
            out.at[i, "dow_gross_z"] = robust_z(
                float(out.at[i, "daily_gross"] or 0), peers or grosses
            )

    if "is_injected_anomaly" in out.columns:
        out["label"] = out["is_injected_anomaly"].astype(int)
    return out


def pick_reason_code(
    row: dict[str, Any] | pd.Series,
    peers: PeerStats | None = None,
    trend: TitleTrend | None = None,
) -> str:
    """Ranked statistical reason for a flagged row."""
    pta = float(row.get("per_theater_avg") or 0)
    theaters = int(row.get("theater_count") or 0)
    gross = float(row.get("daily_gross") or 0)
    peers = peers or PeerStats()
    trend = trend or TitleTrend()

    candidates: list[tuple[float, str]] = []
    if pta >= 8000 or (peers.pta_ratio >= 8 and pta > 3000):
        candidates.append((peers.pta_ratio + 10, "impossible_pta"))
    if peers.pta_z >= 3 or peers.pta_ratio >= 2.5:
        candidates.append((abs(peers.pta_z) + peers.pta_ratio, "pta_peer_outlier"))
    if trend.title_pta_z >= 3 and trend.n_history >= 3:
        candidates.append((abs(trend.title_pta_z) + 1, "title_history_spike"))
    if theaters < 50 and gross > 1_000_000:
        candidates.append((gross / max(theaters, 1) / 1e5, "high_gross_low_theaters"))
    if not candidates:
        return "score_above_threshold"
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


REASON_PLAIN = {
    "impossible_pta": "Per-theater sales look unrealistically high for a normal day",
    "pta_peer_outlier": "Sales per theater are a strong outlier versus titles that day",
    "title_history_spike": "Sales per theater spiked versus this title’s own recent days",
    "high_gross_low_theaters": "High ticket sales with very few theaters",
    "score_above_threshold": "Overall pattern scored above our review line",
}


def reason_plain(code: str | None) -> str:
    if not code:
        return REASON_PLAIN["score_above_threshold"]
    if code in REASON_PLAIN:
        return REASON_PLAIN[code]
    # legacy free-text reasons from older models
    low = code.lower()
    if "theater" in low and "few" in low:
        return REASON_PLAIN["high_gross_low_theaters"]
    if "per-theater" in low or "pta" in low:
        return REASON_PLAIN["pta_peer_outlier"]
    return code


def _parse_money(raw: str | None) -> float | None:
    if raw is None or raw == "":
        return None
    cleaned = re.sub(r"[^\d.]", "", str(raw))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_int(raw: str | None) -> int | None:
    if raw is None or raw == "":
        return None
    cleaned = re.sub(r"[^\d]", "", str(raw))
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def reconcile_extraction(
    fields: dict[str, str],
    settings: Settings | None = None,
    *,
    gross_tol: float = 0.10,
    theater_tol: float = 0.05,
) -> ReconcileResult:
    """Compare extracted report fields to warehouse BOM for same title/date."""
    settings = settings or get_settings()
    title = (fields.get("movie_title") or "").strip()
    report_date = (fields.get("report_date") or "").strip()
    if not title or not report_date:
        return ReconcileResult(
            matched=True,
            movie_title=title or None,
            report_date=report_date or None,
            summary="Not enough fields to reconcile with the warehouse.",
        )

    df = load_daily_frame(settings)
    if df.empty:
        return ReconcileResult(
            matched=True,
            movie_title=title,
            report_date=report_date,
            summary="Warehouse has no daily chart to compare against.",
        )

    day = day_slice(df, report_date)
    hit = day[day["title"].astype(str).str.lower() == title.lower()]
    if hit.empty:
        # fuzzy: title contains
        hit = day[day["title"].astype(str).str.lower().str.contains(title.lower(), regex=False)]
    if hit.empty:
        return ReconcileResult(
            matched=True,
            movie_title=title,
            report_date=report_date,
            summary=(
                f"No warehouse row for “{title}” on {report_date} — "
                f"cannot cross-check numbers."
            ),
        )

    wh = hit.iloc[0]
    wh_row = {
        "title": str(wh["title"]),
        "report_date": str(pd.Timestamp(wh["report_date"]).date()),
        "daily_gross": float(wh["daily_gross"]),
        "theater_count": int(wh["theater_count"]),
        "per_theater_avg": float(wh["per_theater_avg"] or 0),
        "distributor": str(wh.get("distributor") or ""),
    }
    mismatches: list[FieldMismatch] = []

    ext_gross = _parse_money(fields.get("daily_gross"))
    if ext_gross is not None and wh_row["daily_gross"] > 0:
        rel = abs(ext_gross - wh_row["daily_gross"]) / wh_row["daily_gross"]
        if rel > gross_tol:
            mismatches.append(
                FieldMismatch(
                    field_name="daily_gross",
                    extracted=f"${ext_gross:,.0f}",
                    warehouse=f"${wh_row['daily_gross']:,.0f}",
                    rel_error=rel,
                    message=(
                        f"Extracted gross ${ext_gross:,.0f} vs warehouse "
                        f"${wh_row['daily_gross']:,.0f} (Δ {rel:.0%})"
                    ),
                )
            )

    ext_th = _parse_int(fields.get("theater_count"))
    if ext_th is not None and wh_row["theater_count"] > 0:
        rel = abs(ext_th - wh_row["theater_count"]) / wh_row["theater_count"]
        if rel > theater_tol or ext_th != wh_row["theater_count"]:
            # exact theater mismatch always matters if relative > tol OR absolute differ
            if rel > theater_tol:
                mismatches.append(
                    FieldMismatch(
                        field_name="theater_count",
                        extracted=str(ext_th),
                        warehouse=str(wh_row["theater_count"]),
                        rel_error=rel,
                        message=(
                            f"Extracted theaters {ext_th:,} vs warehouse "
                            f"{wh_row['theater_count']:,} (Δ {rel:.0%})"
                        ),
                    )
                )

    if not mismatches:
        return ReconcileResult(
            matched=True,
            movie_title=title,
            report_date=report_date,
            warehouse_row=wh_row,
            summary=(
                f"Extracted numbers for {title} on {report_date} "
                f"match the warehouse within tolerance."
            ),
        )

    return ReconcileResult(
        matched=False,
        movie_title=title,
        report_date=report_date,
        warehouse_row=wh_row,
        mismatches=mismatches,
        summary="; ".join(m.message for m in mismatches),
    )


def sharpest_wow_moves(
    full_df: pd.DataFrame,
    report_date: str,
    top_n: int = 8,
) -> list[dict[str, Any]]:
    """Among top titles that day, find largest |WoW| moves with history."""
    day = day_slice(full_df, report_date)
    if day.empty:
        return []
    day = day.sort_values("daily_gross", ascending=False).head(top_n)
    moves: list[dict[str, Any]] = []
    for _, row in day.iterrows():
        trend = title_trend_for_row(row, full_df)
        if trend.wow_pct is None:
            continue
        moves.append(
            {
                "title": str(row["title"]),
                "wow_pct": float(trend.wow_pct),
                "daily_gross": float(row["daily_gross"]),
            }
        )
    moves.sort(key=lambda m: abs(m["wow_pct"]), reverse=True)
    return moves
