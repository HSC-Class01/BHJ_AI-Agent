"""시행 전후의 기술통계를 계산합니다. 인과효과 추정은 수행하지 않습니다."""
from __future__ import annotations
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "observations.csv"
OUT = ROOT / "data" / "processed" / "summary.json"
POLICY_DATE = pd.Period("2026-07", freq="M")

def period_to_month(value: str):
    value = str(value).strip()
    try:
        if len(value) == 4 and value.isdigit():
            return pd.Period(value, freq="Y").asfreq("M", how="start")
        if "-Q" in value:
            year, quarter = value.split("-Q")
            return pd.Period(f"{year}-{(int(quarter)-1)*3+1:02d}", freq="M")
        return pd.Period(value, freq="M")
    except Exception:
        return pd.NaT

def build_summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"status": "no_data", "message": "검증된 관측 데이터가 아직 없습니다.", "rows": 0, "policy_start": "2026-07"}
    work = df.copy()
    work["month"] = work["period"].map(period_to_month)
    work = work.dropna(subset=["month"])
    work["phase"] = work["month"].map(lambda p: "before" if p < POLICY_DATE else "from_policy")
    groups = []
    for keys, part in work.groupby(["metric", "phase"], dropna=False):
        metric, phase = keys
        groups.append({
            "metric": str(metric), "phase": str(phase), "count": int(len(part)),
            "mean": float(part["value"].mean()), "sum": float(part["value"].sum()),
            "min": float(part["value"].min()), "max": float(part["value"].max()),
            "unit": str(part["unit"].dropna().iloc[0]) if part["unit"].notna().any() else ""
        })
    return {
        "status": "ok", "rows": int(len(work)), "policy_start": "2026-07",
        "period_min": str(work["month"].min()), "period_max": str(work["month"].max()),
        "metrics": groups,
        "caveat": "시행 전후 평균·합계 비교는 기술통계이며 정책의 인과효과를 의미하지 않습니다."
    }

def main() -> None:
    if not DATA.exists():
        df = pd.DataFrame()
    else:
        df = pd.read_csv(DATA)
    summary = build_summary(df)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"분석 요약 저장: {OUT}")

if __name__ == "__main__":
    main()
