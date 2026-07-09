"""Document generation and field extraction with confidence scores."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.db import connect
from app.warehouse import box_office_frame

THEATERS = [
    "AMC Lincoln Square 13",
    "Regal Union Square",
    "Alamo Drafthouse Downtown",
    "Landmark Theatres Westwood",
    "Cinemark Century City",
]


@dataclass
class ExtractedField:
    field_name: str
    field_value: str
    confidence: float


@dataclass
class ExtractionResult:
    doc_id: str
    doc_type: str
    fields: list[ExtractedField]

    def as_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "doc_type": self.doc_type,
            "fields": [asdict(f) for f in self.fields],
        }


def _money(n: float) -> str:
    return f"${n:,.0f}"


def _receipt_text(
    doc_id: str,
    theater: str,
    title: str,
    report_date: str,
    amount: float,
    seats: int,
) -> str:
    showtime = "7:40 PM"
    return f"""========================================
{theater}
TICKET RECEIPT
========================================
Receipt ID: {doc_id}
Date: {report_date}
Showtime: {showtime}

Movie: {title}
Seats: {seats}
Auditorium: 5

Ticket Subtotal: {_money(amount)}
Tax: included
TOTAL: {_money(amount)}

Payment: VISA ****4242
Thank you for choosing {theater.split()[0]}!
========================================
"""


def _report_text(
    doc_id: str,
    title: str,
    report_date: str,
    daily_gross: float,
    theater_count: int,
    distributor: str,
    rank: int,
) -> str:
    pta = daily_gross / theater_count if theater_count else 0
    return f"""================================================
DOMESTIC BOX OFFICE DAILY REPORT
================================================
Report ID: {doc_id}
Report Date: {report_date}
Chart: Daily Top Grossing

Rank: #{rank}
Title: {title}
Distributor: {distributor}
Daily Gross: {_money(daily_gross)}
Theater Count: {theater_count:,}
Per-Theater Average: {_money(pta)}

Source: Box Office Mojo (cached)
Generated for DocPulse demo pipeline
================================================
"""


def generate_documents(
    settings: Settings | None = None,
    max_reports: int = 40,
    max_receipts: int = 30,
) -> dict[str, int]:
    """Generate synthetic docs from warehouse BOM rows; write golden labels."""
    settings = settings or get_settings()
    settings.ensure_dirs()
    df = box_office_frame(settings)
    if df.empty:
        raise RuntimeError("Warehouse empty — run seed_warehouse first")

    docs_dir = settings.docs_dir
    # Clear previous generated docs
    for p in docs_dir.glob("*.txt"):
        p.unlink()

    golden: list[dict[str, Any]] = []
    report_rows = df.head(max_reports)
    receipt_rows = df.sample(
        n=min(max_receipts, len(df)), random_state=11
    ).reset_index(drop=True)

    with connect(settings) as conn:
        conn.execute("DELETE FROM extractions")
        conn.execute("DELETE FROM documents")

        for i, row in report_rows.iterrows():
            doc_id = f"report-{i:04d}"
            path = docs_dir / f"{doc_id}.txt"
            text = _report_text(
                doc_id,
                row["title"],
                row["report_date"],
                float(row["daily_gross"]),
                int(row["theater_count"]),
                str(row["distributor"] or "Unknown"),
                int(row["rank"] or 0),
            )
            path.write_text(text, encoding="utf-8")
            conn.execute(
                """
                INSERT INTO documents (doc_id, doc_type, file_path, movie_title, report_date)
                VALUES (?, 'report', ?, ?, ?)
                """,
                (doc_id, str(path), row["title"], row["report_date"]),
            )
            fields = {
                "movie_title": row["title"],
                "report_date": row["report_date"],
                "daily_gross": str(int(row["daily_gross"])),
                "theater_count": str(int(row["theater_count"])),
                "distributor": str(row["distributor"] or "Unknown"),
                "rank": str(int(row["rank"] or 0)),
            }
            golden.append({"doc_id": doc_id, "doc_type": "report", "fields": fields})

        for i, row in receipt_rows.iterrows():
            doc_id = f"receipt-{i:04d}"
            path = docs_dir / f"{doc_id}.txt"
            theater = THEATERS[i % len(THEATERS)]
            seats = 2 + (i % 3)
            amount = round(seats * 16.5, 2)
            text = _receipt_text(
                doc_id, theater, row["title"], row["report_date"], amount, seats
            )
            path.write_text(text, encoding="utf-8")
            conn.execute(
                """
                INSERT INTO documents (doc_id, doc_type, file_path, movie_title, report_date)
                VALUES (?, 'receipt', ?, ?, ?)
                """,
                (doc_id, str(path), row["title"], row["report_date"]),
            )
            fields = {
                "movie_title": row["title"],
                "report_date": row["report_date"],
                "theater": theater,
                "total": f"{amount:.2f}",
                "seats": str(seats),
            }
            golden.append({"doc_id": doc_id, "doc_type": "receipt", "fields": fields})

    golden_path = settings.data_dir / "golden_extractions.json"
    golden_path.write_text(json.dumps(golden, indent=2), encoding="utf-8")
    return {"reports": len(report_rows), "receipts": len(receipt_rows), "golden": len(golden)}


def extract_from_text(
    text: str,
    doc_id: str = "adhoc",
    settings: Settings | None = None,
    *,
    calibrate: bool = True,
) -> ExtractionResult:
    """Rule-based extractor with confidence scores; optional warehouse calibration."""
    doc_type = "report" if "BOX OFFICE DAILY REPORT" in text.upper() else "receipt"
    fields: list[ExtractedField] = []

    def add(name: str, pattern: str, conf: float, transform=None) -> None:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if not m:
            fields.append(ExtractedField(name, "", 0.15))
            return
        val = m.group(1).strip()
        if transform:
            val = transform(val)
        fields.append(ExtractedField(name, val, conf))

    def strip_money(v: str) -> str:
        return re.sub(r"[$,]", "", v).replace(",", "")

    def strip_commas(v: str) -> str:
        return v.replace(",", "")

    if doc_type == "report":
        add("movie_title", r"^Title:\s*(.+)$", 0.97)
        add("report_date", r"^Report Date:\s*(\d{4}-\d{2}-\d{2})", 0.96)
        add("daily_gross", r"^Daily Gross:\s*(\$[\d,]+)", 0.95, strip_money)
        add("theater_count", r"^Theater Count:\s*([\d,]+)", 0.93, strip_commas)
        add("distributor", r"^Distributor:\s*(.+)$", 0.94)
        add("rank", r"^Rank:\s*#(\d+)", 0.92)
    else:
        add("movie_title", r"^Movie:\s*(.+)$", 0.96)
        add("report_date", r"^Date:\s*(\d{4}-\d{2}-\d{2})", 0.95)
        add(
            "theater",
            r"^(AMC|Regal|Alamo|Landmark|Cinemark|IPIC|ArcLight|Harkins).+$",
            0.90,
        )
        # theater is first non-separator line often — fallback:
        if fields[-1].field_value == "" or fields[-1].confidence < 0.5:
            lines = [
                ln.strip()
                for ln in text.splitlines()
                if ln.strip() and not ln.startswith("=")
            ]
            if lines:
                fields[-1] = ExtractedField("theater", lines[0], 0.88)
        add("total", r"^TOTAL:\s*(\$[\d,.]+)", 0.97, strip_money)
        add("seats", r"^Seats:\s*(\d+)", 0.94)

    result = ExtractionResult(doc_id=doc_id, doc_type=doc_type, fields=fields)
    if calibrate and doc_type == "report":
        result = calibrate_against_warehouse(result, settings)
    return result


def calibrate_against_warehouse(
    result: ExtractionResult,
    settings: Settings | None = None,
) -> ExtractionResult:
    """Bump confidence on warehouse match; cap confidence on mismatch."""
    from app.stats import reconcile_extraction  # noqa: PLC0415

    fmap = {f.field_name: f.field_value for f in result.fields}
    recon = reconcile_extraction(fmap, settings)
    if not recon.warehouse_row and recon.matched:
        return result

    mismatch_fields = {m.field_name for m in recon.mismatches}
    calibrated: list[ExtractedField] = []
    for f in result.fields:
        conf = f.confidence
        if f.field_name in mismatch_fields:
            conf = min(conf, 0.45)
        elif recon.matched and f.field_name in ("daily_gross", "theater_count"):
            if f.field_value:
                conf = min(0.99, conf + 0.03)
        calibrated.append(
            ExtractedField(f.field_name, f.field_value, round(conf, 4))
        )
    return ExtractionResult(
        doc_id=result.doc_id, doc_type=result.doc_type, fields=calibrated
    )


def extract_file(
    path: Path,
    doc_id: str | None = None,
    settings: Settings | None = None,
) -> ExtractionResult:
    text = path.read_text(encoding="utf-8")
    return extract_from_text(text, doc_id or path.stem, settings=settings)


def extract_and_store(settings: Settings | None = None) -> int:
    """Run extraction over all generated docs and persist fields."""
    settings = settings or get_settings()
    with connect(settings) as conn:
        cur = conn.execute("SELECT doc_id, file_path FROM documents")
        rows = cur.fetchall()
        conn.execute("DELETE FROM extractions")
        count = 0
        for row in rows:
            doc_id = row[0]
            path = Path(row[1])
            result = extract_file(path, doc_id, settings=settings)
            for f in result.fields:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO extractions
                    (doc_id, field_name, field_value, confidence)
                    VALUES (?, ?, ?, ?)
                    """,
                    (doc_id, f.field_name, f.field_value, f.confidence),
                )
                count += 1
    return count
