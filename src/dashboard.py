"""Render the dashboard from the public aggregate observations in the repository."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path

import pandas as pd

from src.analysis import period_to_month, phase_for

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
TEMPLATE = ROOT / "dashboard" / "index.html"


def render_dashboard() -> str:
    source = DATA / "observations.csv"
    rows = []
    if source.is_file():
        with source.open(encoding="utf-8-sig", newline="") as handle:
            for record in csv.DictReader(handle):
                period = record.get("period", "").strip()
                month = period_to_month(period)
                try:
                    value = float(record.get("value") or "nan")
                except ValueError:
                    continue
                if pd.isna(month) or not math.isfinite(value):
                    continue

                code = re.search(r"\(([A-Z][A-Z0-9]{3,9}):", record.get("source", ""))
                rows.append({
                    **record,
                    "period": period,
                    "value": value,
                    "phase": phase_for(period, month),
                    "code": code[1] if code else "미기재",
                    "dimension": record.get("dimension") or "unspecified",
                })

    diagnostics = DATA / "ingest_diagnostics.json"
    sources = json.loads(diagnostics.read_text(encoding="utf-8")).get("sources", []) if diagnostics.is_file() else []
    payload = json.dumps({"rows": rows, "sources": sources}, ensure_ascii=False, allow_nan=False)
    return TEMPLATE.read_text(encoding="utf-8").replace("__DASHBOARD_DATA__", payload.replace("<", "\\u003c"), 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_dashboard(), encoding="utf-8")


if __name__ == "__main__":
    main()
