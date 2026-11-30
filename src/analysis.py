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
            return pd.Period(f"{value}-01", freq="M")
        if "-Q" in value:
            year, quarter = value.split("-Q")
            return pd.Period(f"{year}-{(int(quarter)-1)*3+1:02d}", freq="M")
        return pd.Period(value, freq="M")
    except Exception:
        return pd.NaT

def phase_for(period: str, month):
    # 2026 연간통계는 시행 전 6개월+시행 후 6개월이 섞여 전후 분류가 불가능합니다.
    if str(period).strip() == "2026":
        return "transition_year_unclassified"
    return "before" if month < POLICY_DATE else "from_policy"

def build_summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"status": "no_data", "message": "검증된 관측 데이터가 아직 없습니다.", "rows": 0, "policy_start": "2026-07"}
    work = df.copy()
    work["month"] = work["period"].map(period_to_month)
    work = work.dropna(subset=["month"])
    work["phase"] = [phase_for(p, m) for p, m in zip(work["period"], work["month"])]
    groups = []
    for keys, part in work.groupby(["metric", "phase", "unit"], dropna=False):
        metric, phase, unit = keys
        groups.append({
            "metric": str(metric), "phase": str(phase), "count": int(len(part)),
            "mean": float(part["value"].mean()), "sum": float(part["value"].sum()),
            "min": float(part["value"].min()), "max": float(part["value"].max()),
            "unit": str(unit) if pd.notna(unit) else ""
        })
    return {
        "status": "ok", "rows": int(len(work)), "policy_start": "2026-07",
        "period_min": str(work["month"].min()), "period_max": str(work["month"].max()),
        "metrics": groups,
        "caveat": "시행 전후 비교는 기술통계입니다. 2026년 연간 자료는 전환연도 혼합자료로 분류하여 전후 비교에서 제외합니다."
    }

def main() -> None:
    df = pd.read_csv(DATA) if DATA.exists() else pd.DataFrame()
    summary = build_summary(df)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"분석 요약 저장: {OUT}")

if __name__ == "__main__":
    main()
