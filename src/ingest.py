"""공공 집계 CSV를 표준 스키마로 수집·검증합니다.

지원:
- 표준 스키마 CSV: PUBLIC_DATA_CSV_URL 또는 data/raw/observations.csv
- HIRA 의료행위별 시도별 CSV: data/raw/hira_by_region.csv
- HIRA 의료행위별 의료기관 종별 CSV: data/raw/hira_by_provider.csv

HIRA 연간 통계는 진료년도 단위입니다. 월별 자료인 것처럼 변환하지 않습니다.
"""
from __future__ import annotations
import os
from io import StringIO
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"
REQUIRED = {"period", "metric", "value", "source"}
OPTIONAL = ["region", "provider_type", "unit", "retrieved_at"]
HIRA_CODE_LABELS = {
    "MX122": "도수치료(비급여 코드, 제도 전환 전 비교 참고)",
    "KR001": "관리급여 도수치료(상급종합병원·종합병원·병원)",
    "KR002": "관리급여 도수치료(요양병원·정신병원)",
    "KR003": "관리급여 도수치료(치과병원 내 의과)",
    "KR004": "관리급여 도수치료(한방병원 내 의과)",
    "KR005": "관리급여 도수치료(보건의료원 내 의과)",
    "KR006": "관리급여 도수치료(의원)",
}
HIRA_CODES = set(HIRA_CODE_LABELS)

def _read_csv(path: Path) -> pd.DataFrame:
    # 공공데이터 CSV는 UTF-8-SIG 또는 CP949인 경우가 있어 순차 시도합니다.
    for encoding in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            return pd.read_csv(path, encoding=encoding, dtype=str)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"CSV 인코딩을 판독할 수 없습니다: {path}")

def _find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    normalized = {str(c).strip().replace(" ", ""): c for c in df.columns}
    for candidate in candidates:
        key = candidate.replace(" ", "")
        if key in normalized:
            return normalized[key]
    return None

def _hira_to_standard(path: Path, source_label: str, dimension: str) -> pd.DataFrame:
    df = _read_csv(path)
    code_col = _find_col(df, ["행위코드", "EDI수가코드", "수가코드"])
    year_col = _find_col(df, ["진료년도", "통계기준진료년도"])
    if not code_col or not year_col:
        raise ValueError(
            f"{path.name}: HIRA 파일에서 행위코드/진료년도 열을 찾지 못했습니다. "
            f"실제 열 이름={list(df.columns)}"
        )
    code = df[code_col].astype(str).str.strip().str.upper()
    df = df.loc[code.isin(HIRA_CODES)].copy()
    if df.empty:
        return pd.DataFrame(columns=["period", "region", "provider_type", "metric", "value", "unit", "source", "retrieved_at"])
    code = df[code_col].astype(str).str.strip().str.upper()
    period = df[year_col].astype(str).str.extract(r"(20\d{2})", expand=False)
    region_col = _find_col(df, ["시도", "시도구분", "지역"])
    provider_col = _find_col(df, ["요양기관종별", "의료기관종별", "기관종별", "종별", "표시과목"])
    field_map = [
        (["환자수"], "patients", "명"),
        (["명세서건수", "명세서청구건수"], "claim_cases", "건"),
        (["의료행위총사용량", "총사용량"], "procedure_volume", "회/단위(원자료 정의 확인)"),
        (["의료행위청구금액", "진료행위청구금액", "청구금액"], "claimed_amount", "원"),
    ]
    records = []
    for raw_col_names, metric, unit in field_map:
        col = _find_col(df, raw_col_names)
        if not col:
            continue
        values = pd.to_numeric(df[col].astype(str).str.replace(",", "", regex=False), errors="coerce")
        for idx in df.index:
            if pd.isna(values.loc[idx]) or pd.isna(period.loc[idx]):
                continue
            records.append({
                "period": str(period.loc[idx]),
                "region": str(df.loc[idx, region_col]) if region_col else "",
                "provider_type": str(df.loc[idx, provider_col]) if provider_col else "",
                "metric": metric,
                "value": float(values.loc[idx]),
                "unit": unit,
                "source": f"{source_label} ({code.loc[idx]}: {HIRA_CODE_LABELS[code.loc[idx]]})",
                "retrieved_at": pd.Timestamp.utcnow().strftime("%Y-%m-%d"),
                "dimension": dimension,
            })
    return pd.DataFrame(records)

def load_source() -> pd.DataFrame:
    frames = []
    url = os.getenv("PUBLIC_DATA_CSV_URL", "").strip()
    if url:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        try:
            remote = pd.read_csv(StringIO(response.content.decode("utf-8-sig")), dtype=str)
        except UnicodeDecodeError:
            remote = pd.read_csv(StringIO(response.content.decode("cp949")), dtype=str)
        frames.append(remote)
    local_standard = RAW_DIR / "observations.csv"
    if local_standard.exists():
        frames.append(_read_csv(local_standard))
    region_file = RAW_DIR / "hira_by_region.csv"
    if region_file.exists():
        frames.append(_hira_to_standard(region_file, "HIRA 의료행위별 시도별 건강보험 진료 통계", "region"))
    provider_file = RAW_DIR / "hira_by_provider.csv"
    if provider_file.exists():
        frames.append(_hira_to_standard(provider_file, "HIRA 의료행위별 의료기관 종별 건강보험 진료 통계", "provider"))
    specialty_file = RAW_DIR / "hira_by_specialty.csv"
    if specialty_file.exists():
        frames.append(_hira_to_standard(specialty_file, "HIRA 의원급 표시과목별 행위 통계", "specialty"))
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame(columns=sorted(REQUIRED | set(OPTIONAL)))

def validate(df: pd.DataFrame) -> pd.DataFrame:
    # HIRA 원자료에는 한글 열 이름이 있으므로 표준 스키마 변환 후 검증합니다.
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
    out["value"] = pd.to_numeric(out["value"].astype(str).str.replace(",", "", regex=False), errors="coerce")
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
    if df.empty:
        print("데이터 없음: 원자료 CSV를 data/raw/에 넣거나 PUBLIC_DATA_CSV_URL을 설정하세요.")

if __name__ == "__main__":
    main()
