"""Fetch daily/weekend Box Office Mojo charts via boxoffice-api → CSV cache.

Usage:
    python -m scripts.fetch_box_office

Writes data/cache/daily_box_office.csv. `make demo` never calls this —
it only reads the cache. If the live scrape fails, the committed seed
CSV remains in place.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402


def _parse_money(val) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace("$", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_int(val) -> int:
    if val is None:
        return 0
    if isinstance(val, int):
        return val
    s = str(val).replace(",", "").strip()
    try:
        return int(float(s))
    except ValueError:
        return 0


def _normalize_rows(rows: list, report_date: str, chart_type: str) -> list[dict]:
    out = []
    for i, item in enumerate(rows or []):
        if not isinstance(item, dict):
            continue
        # boxoffice-api field names vary slightly across versions
        title = (
            item.get("title")
            or item.get("movie")
            or item.get("Movie")
            or item.get("name")
            or ""
        )
        if not title:
            continue
        gross = _parse_money(
            item.get("daily")
            or item.get("gross")
            or item.get("Daily")
            or item.get("revenue")
            or item.get("weekend")
            or 0
        )
        theaters = _parse_int(
            item.get("theaters")
            or item.get("Theaters")
            or item.get("theatre")
            or item.get("theater_count")
            or 0
        )
        distributor = (
            item.get("distributor")
            or item.get("Distributor")
            or item.get("studio")
            or "Unknown"
        )
        rank = _parse_int(item.get("rank") or item.get("Rank") or (i + 1))
        out.append(
            {
                "report_date": report_date,
                "title": str(title).strip(),
                "daily_gross": gross,
                "theater_count": theaters,
                "distributor": str(distributor).strip(),
                "rank": rank,
                "chart_type": chart_type,
            }
        )
    return out


def fetch_live(days: int = 21, weekends: int = 6) -> pd.DataFrame:
    from boxoffice_api import BoxOffice

    box = BoxOffice()
    rows: list[dict] = []
    today = date.today()

    for offset in range(days):
        d = today - timedelta(days=offset + 1)
        ds = d.isoformat()
        try:
            daily = box.get_daily(ds)
            rows.extend(_normalize_rows(daily, ds, "daily"))
            print(f"  daily {ds}: {len(daily or [])} titles")
        except Exception as exc:  # noqa: BLE001
            print(f"  daily {ds}: skipped ({exc})")

    # Recent weekends (ISO week approx)
    for w in range(weekends):
        d = today - timedelta(weeks=w + 1)
        year, week, _ = d.isocalendar()
        try:
            weekend = box.get_weekend(year=year, week=week)
            # Use Friday of that ISO week as report_date
            friday = date.fromisocalendar(year, week, 5).isoformat()
            rows.extend(_normalize_rows(weekend, friday, "weekend"))
            print(f"  weekend {year}-W{week:02d}: {len(weekend or [])} titles")
        except Exception as exc:  # noqa: BLE001
            print(f"  weekend {year}-W{week:02d}: skipped ({exc})")

    if not rows:
        raise RuntimeError("No rows fetched from boxoffice-api")
    return pd.DataFrame(rows)


def write_seed_fallback(path: Path) -> pd.DataFrame:
    """Committed-quality seed so clone-and-run works without network."""
    # Representative mid-2024 domestic daily chart rows (illustrative but realistic)
    seed = [
        ("2024-06-21", "Inside Out 2", 42500000, 4440, "Walt Disney Studios", 1),
        ("2024-06-21", "The Watchers", 7100000, 3356, "Warner Bros.", 2),
        ("2024-06-21", "Bad Boys: Ride or Die", 6800000, 3485, "Sony Pictures", 3),
        ("2024-06-21", "The Garfield Movie", 3200000, 3412, "Sony Pictures", 4),
        ("2024-06-21", "Kingdom of the Planet of the Apes", 2100000, 2890, "20th Century", 5),
        ("2024-06-22", "Inside Out 2", 38200000, 4440, "Walt Disney Studios", 1),
        ("2024-06-22", "The Watchers", 5900000, 3356, "Warner Bros.", 2),
        ("2024-06-22", "Bad Boys: Ride or Die", 5400000, 3485, "Sony Pictures", 3),
        ("2024-06-22", "The Garfield Movie", 2800000, 3412, "Sony Pictures", 4),
        ("2024-06-22", "Kingdom of the Planet of the Apes", 1800000, 2750, "20th Century", 5),
        ("2024-06-23", "Inside Out 2", 22100000, 4440, "Walt Disney Studios", 1),
        ("2024-06-23", "Bad Boys: Ride or Die", 4100000, 3485, "Sony Pictures", 2),
        ("2024-06-23", "The Watchers", 3900000, 3356, "Warner Bros.", 3),
        ("2024-06-23", "The Garfield Movie", 2100000, 3400, "Sony Pictures", 4),
        ("2024-06-23", "IF", 1500000, 3100, "Paramount Pictures", 5),
        ("2024-06-28", "Inside Out 2", 18500000, 4440, "Walt Disney Studios", 1),
        ("2024-06-28", "A Quiet Place: Day One", 15200000, 3647, "Paramount Pictures", 2),
        ("2024-06-28", "Horizon: An American Saga", 4100000, 3334, "Warner Bros.", 3),
        ("2024-06-28", "Bad Boys: Ride or Die", 3200000, 3200, "Sony Pictures", 4),
        ("2024-06-28", "The Watchers", 1800000, 2800, "Warner Bros.", 5),
        ("2024-06-29", "Inside Out 2", 16200000, 4440, "Walt Disney Studios", 1),
        ("2024-06-29", "A Quiet Place: Day One", 12800000, 3647, "Paramount Pictures", 2),
        ("2024-06-29", "Horizon: An American Saga", 3500000, 3334, "Warner Bros.", 3),
        ("2024-06-29", "Bad Boys: Ride or Die", 2800000, 3100, "Sony Pictures", 4),
        ("2024-06-29", "Despicable Me 4", 0, 0, "Universal", 99),  # placeholder filtered later
        ("2024-06-30", "Inside Out 2", 9800000, 4440, "Walt Disney Studios", 1),
        ("2024-06-30", "A Quiet Place: Day One", 7200000, 3647, "Paramount Pictures", 2),
        ("2024-06-30", "Horizon: An American Saga", 2100000, 3200, "Warner Bros.", 3),
        ("2024-06-30", "Bad Boys: Ride or Die", 1900000, 3000, "Sony Pictures", 4),
        ("2024-06-30", "The Garfield Movie", 1100000, 2500, "Sony Pictures", 5),
        ("2024-07-05", "Despicable Me 4", 28000000, 4032, "Universal", 1),
        ("2024-07-05", "Inside Out 2", 11200000, 4100, "Walt Disney Studios", 2),
        ("2024-07-05", "A Quiet Place: Day One", 4500000, 3400, "Paramount Pictures", 3),
        ("2024-07-05", "Longlegs", 4200000, 2810, "Neon", 4),
        ("2024-07-05", "Horizon: An American Saga", 1200000, 2800, "Warner Bros.", 5),
        ("2024-07-06", "Despicable Me 4", 24500000, 4032, "Universal", 1),
        ("2024-07-06", "Inside Out 2", 9800000, 4100, "Walt Disney Studios", 2),
        ("2024-07-06", "Longlegs", 3800000, 2810, "Neon", 3),
        ("2024-07-06", "A Quiet Place: Day One", 3600000, 3300, "Paramount Pictures", 4),
        ("2024-07-06", "Twisters", 0, 0, "Universal", 99),
        ("2024-07-07", "Despicable Me 4", 14200000, 4032, "Universal", 1),
        ("2024-07-07", "Inside Out 2", 6100000, 4000, "Walt Disney Studios", 2),
        ("2024-07-07", "Longlegs", 2500000, 2810, "Neon", 3),
        ("2024-07-07", "A Quiet Place: Day One", 2100000, 3100, "Paramount Pictures", 4),
        ("2024-07-07", "The Bikeriders", 980000, 2200, "Focus Features", 5),
        ("2024-07-12", "Despicable Me 4", 9800000, 3900, "Universal", 1),
        ("2024-07-12", "Twisters", 8100000, 4151, "Universal", 2),
        ("2024-07-12", "Inside Out 2", 5200000, 3600, "Walt Disney Studios", 3),
        ("2024-07-12", "Longlegs", 2100000, 2700, "Neon", 4),
        ("2024-07-12", "A Quiet Place: Day One", 1500000, 2800, "Paramount Pictures", 5),
        ("2024-07-13", "Twisters", 15200000, 4151, "Universal", 1),
        ("2024-07-13", "Despicable Me 4", 8900000, 3900, "Universal", 2),
        ("2024-07-13", "Inside Out 2", 4800000, 3500, "Walt Disney Studios", 3),
        ("2024-07-13", "Longlegs", 1900000, 2650, "Neon", 4),
        ("2024-07-13", "Fly Me to the Moon", 1700000, 3400, "Columbia Pictures", 5),
        ("2024-07-14", "Twisters", 9800000, 4151, "Universal", 1),
        ("2024-07-14", "Despicable Me 4", 5200000, 3800, "Universal", 2),
        ("2024-07-14", "Inside Out 2", 3100000, 3400, "Walt Disney Studios", 3),
        ("2024-07-14", "Longlegs", 1400000, 2500, "Neon", 4),
        ("2024-07-14", "Fly Me to the Moon", 1100000, 3300, "Columbia Pictures", 5),
        ("2024-07-19", "Twisters", 7200000, 4000, "Universal", 1),
        ("2024-07-19", "Despicable Me 4", 4100000, 3500, "Universal", 2),
        ("2024-07-19", "Deadpool & Wolverine", 0, 0, "Walt Disney Studios", 99),
        ("2024-07-19", "Inside Out 2", 2800000, 3000, "Walt Disney Studios", 3),
        ("2024-07-19", "Longlegs", 980000, 2200, "Neon", 4),
        ("2024-07-20", "Twisters", 6500000, 4000, "Universal", 1),
        ("2024-07-20", "Despicable Me 4", 3800000, 3400, "Universal", 2),
        ("2024-07-20", "Inside Out 2", 2500000, 2900, "Walt Disney Studios", 3),
        ("2024-07-20", "Longlegs", 850000, 2100, "Neon", 4),
        ("2024-07-20", "Fly Me to the Moon", 620000, 2500, "Columbia Pictures", 5),
        ("2024-07-21", "Twisters", 4200000, 3900, "Universal", 1),
        ("2024-07-21", "Despicable Me 4", 2400000, 3200, "Universal", 2),
        ("2024-07-21", "Inside Out 2", 1800000, 2700, "Walt Disney Studios", 3),
        ("2024-07-21", "Longlegs", 610000, 2000, "Neon", 4),
        ("2024-07-21", "The Instigators", 540000, 2800, "Apple Original Films", 5),
        # Weekend rollups
        ("2024-06-21", "Inside Out 2", 154000000, 4440, "Walt Disney Studios", 1),
        ("2024-06-21", "The Watchers", 19300000, 3356, "Warner Bros.", 2),
        ("2024-06-21", "Bad Boys: Ride or Die", 18600000, 3485, "Sony Pictures", 3),
        ("2024-06-28", "Inside Out 2", 57000000, 4440, "Walt Disney Studios", 1),
        ("2024-06-28", "A Quiet Place: Day One", 52200000, 3647, "Paramount Pictures", 2),
        ("2024-07-05", "Despicable Me 4", 75000000, 4032, "Universal", 1),
        ("2024-07-05", "Inside Out 2", 32000000, 4100, "Walt Disney Studios", 2),
        ("2024-07-12", "Twisters", 54000000, 4151, "Universal", 1),
        ("2024-07-12", "Despicable Me 4", 28000000, 3900, "Universal", 2),
    ]
    rows = []
    for report_date, title, gross, theaters, dist, rank in seed:
        if theaters == 0 and gross == 0:
            continue
        chart = "weekend" if gross > 50_000_000 and rank <= 2 and report_date in {
            "2024-06-21", "2024-06-28", "2024-07-05", "2024-07-12"
        } and title in {
            "Inside Out 2", "A Quiet Place: Day One", "Despicable Me 4", "Twisters", "The Watchers"
        } and gross >= 50_000_000 else "daily"
        # Simpler: mark known weekend totals
        if (report_date, title, gross) in {
            ("2024-06-21", "Inside Out 2", 154000000),
            ("2024-06-21", "The Watchers", 19300000),
            ("2024-06-21", "Bad Boys: Ride or Die", 18600000),
            ("2024-06-28", "Inside Out 2", 57000000),
            ("2024-06-28", "A Quiet Place: Day One", 52200000),
            ("2024-07-05", "Despicable Me 4", 75000000),
            ("2024-07-05", "Inside Out 2", 32000000),
            ("2024-07-12", "Twisters", 54000000),
            ("2024-07-12", "Despicable Me 4", 28000000),
        }:
            chart = "weekend"
        else:
            chart = "daily"
        rows.append(
            {
                "report_date": report_date,
                "title": title,
                "daily_gross": gross,
                "theater_count": theaters,
                "distributor": dist,
                "rank": rank,
                "chart_type": chart,
            }
        )
    df = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    path = settings.box_office_cache

    print("==> Fetching Box Office Mojo via boxoffice-api...")
    try:
        df = fetch_live()
        # Drop empty / zero-theater noise
        df = df[(df["daily_gross"] > 0) & (df["theater_count"] > 0)].copy()
        df = df.drop_duplicates(subset=["title", "report_date", "chart_type"])
        df.to_csv(path, index=False)
        print(f"\nWrote {len(df):,} rows → {path}")
    except Exception as exc:  # noqa: BLE001
        print(f"\nLive fetch failed: {exc}")
        print("Writing committed seed fallback so `make demo` still works...")
        df = write_seed_fallback(path)
        print(f"Wrote {len(df):,} seed rows → {path}")


if __name__ == "__main__":
    main()
