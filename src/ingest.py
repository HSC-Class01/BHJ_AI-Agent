"""공개 집계 CSV를 표준 스키마로 수집·검증합니다."""
from __future__ import annotations
import os
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"
REQUIRED = {"period", "metric", "value", "source"}
OPTIONAL = ["region", "provider_type", "unit", "retrieved_at"]

def load_source() -> pd.DataFrame:
    url = os.getenv("PUBLIC_DATA_CSV_URL", "").strip()
    local = RAW_DIR / "observations.csv"
    if url:
        response = requests.get(url, timeout=45)
        response.raise_for_status()
        from io import StringIO
        return pd.read_csv(StringIO(response.content.decode("utf-8-sig")))
    if local.exists():
        return pd.read_csv(local)
    return pd.DataFrame(columns=sorted(REQUIRED | set(OPTIONAL)))

def validate(df: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"필수 필드 누락: {', '.join(sorted(missing))}")
    out = df.copy()
    for col in OPTIONAL:
        if col not in out.columns:
            out[col] = ""
    out["period"] = out["period"].astype(str).str.strip()
    out["metric"] = out["metric"].astype(str).str.strip()
    out["source"] = out["source"].astype(str).str.strip()
    out["value"] = pd.to_numeric(out["value"], errors="coerce")
    out = out.dropna(subset=["value"])
    out = out[(out["period"] != "") & (out["metric"] != "") & (out["source"] != "")]
    out = out.drop_duplicates()
    return out[["period", "region", "provider_type", "metric", "value", "unit", "source", "retrieved_at"]]

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = validate(load_source())
    target = OUT_DIR / "observations.csv"
    df.to_csv(target, index=False, encoding="utf-8-sig")
    print(f"저장 완료: {target} ({len(df)} rows)")

if __name__ == "__main__":
    main()
