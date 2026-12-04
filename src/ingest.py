"""공공 집계 CSV를 표준 스키마로 수집·검증합니다.
원본 한글 파일명과 표준 파일명을 모두 자동 탐색하며, 연간 자료를 월별 자료로 위장하지 않습니다.
"""
from __future__ import annotations
import os
import re
from io import StringIO
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"
REQUIRED = {"period", "metric", "value", "source"}
OPTIONAL = ["region", "provider_type", "unit", "retrieved_at", "dimension"]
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
    errors = []
    for encoding in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            return pd.read_csv(path, encoding=encoding, dtype=str, low_memory=False)
        except UnicodeDecodeError as exc:
            errors.append(str(exc))
    raise ValueError(f"CSV 인코딩 판독 실패: {path.name}; {errors[-1] if errors else ''}")

def _find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    normalized = {str(c).strip().replace(" ", "").replace("\ufeff", ""): c for c in df.columns}
    for candidate in candidates:
        key = candidate.replace(" ", "")
        if key in normalized:
            return normalized[key]
    return None

def _find_source_files(kind: str) -> list[Path]:
    canonical = RAW_DIR / f"hira_by_{kind}.csv"
    keywords = {
        "region": ("시도별", "지역별"),
        "specialty": ("표시과목",),
        "provider": ("기관종별", "기관 종별"),
    }[kind]
    snapshots = [
        path for path in RAW_DIR.glob("*.csv")
        if any(word in path.name for word in keywords)
        and (kind != "region" or "표시과목" not in path.name)
    ]
    snapshots.sort(
        key=lambda path: ((re.search(r"\d{8}$", path.stem) or [""])[0], path.name),
        reverse=True,
    )
    return ([canonical] if canonical.is_file() else []) + snapshots

def _hira_to_standard(path: Path, source_label: str, dimension: str) -> tuple[pd.DataFrame, dict]:
    df = _read_csv(path)
    code_col = _find_col(df, ["행위코드", "EDI수가코드", "수가코드", "행위코드(EDI)", "코드"])
    name_col = _find_col(df, ["행위명", "수가명", "의료행위명", "항목명"])
    year_col = _find_col(df, ["진료년도", "통계기준진료년도", "기준년도", "연도"])
    if not year_col:
        raise ValueError(f"{path.name}: 진료년도 열을 찾지 못했습니다. 실제 열={list(df.columns)}")
    if not code_col and not name_col:
        raise ValueError(f"{path.name}: 행위코드/행위명 열을 찾지 못했습니다. 실제 열={list(df.columns)}")

    code = df[code_col].fillna("").astype(str).str.strip().str.upper() if code_col else pd.Series("", index=df.index)
    name = df[name_col].fillna("").astype(str).str.strip() if name_col else pd.Series("", index=df.index)
    code_match = code.isin(HIRA_CODES)
    name_match = name.str.contains("도수치료", case=False, na=False)
    selected = code_match | name_match
    matched = df.loc[selected].copy()
    selected_codes = sorted(code.loc[selected].replace("", pd.NA).dropna().unique().tolist())
    coverage = df[year_col].str.extract(r"((?:19|20)\d{2})", expand=False)
    year = coverage.loc[matched.index]
    region_col = _find_col(matched, ["시도", "시도구분", "지역"])
    provider_col = _find_col(matched, ["요양기관종별", "의료기관종별", "기관종별", "종별", "표시과목"])
    field_map = [
        (["환자수"], "patients", "명"),
        (["명세서건수", "명세서청구건수"], "claim_cases", "건"),
        (["의료행위총사용량", "총사용량"], "procedure_volume", "원자료 단위 확인 필요"),
        (["의료행위청구금액", "진료행위청구금액", "청구금액", "진료금액"], "claimed_amount", "원"),
    ]
    records = []
    for raw_names, metric, unit in field_map:
        col = _find_col(matched, raw_names)
        if not col:
            continue
        values = pd.to_numeric(matched[col].astype(str).str.replace(",", "", regex=False), errors="coerce")
        for idx in matched.index:
            if pd.isna(values.loc[idx]) or pd.isna(year.loc[idx]):
                continue
            raw_code = str(code.loc[idx])
            label = HIRA_CODE_LABELS.get(raw_code, str(name.loc[idx]) or "도수치료 관련 행위(명칭 확인 필요)")
            records.append({
                "period": str(year.loc[idx]),
                "region": str(matched.loc[idx, region_col]) if region_col else "",
                "provider_type": str(matched.loc[idx, provider_col]) if provider_col else "",
                "metric": metric,
                "value": float(values.loc[idx]),
                "unit": unit,
                "source": f"{source_label} / {path.name} ({raw_code or label}: {label})",
                "retrieved_at": pd.Timestamp.utcnow().strftime("%Y-%m-%d"),
                "dimension": dimension,
            })
    diagnostics = {
        "file": path.name, "dimension": dimension, "source_rows": int(len(df)),
        "matched_rows": int(len(matched)), "matched_codes": selected_codes,
        "columns": [str(c) for c in df.columns],
        "warning": None if len(matched) else "도수치료 코드(MX122, KR001~KR006) 또는 행위명 '도수치료'가 원자료에서 발견되지 않았습니다."
    }
    diagnostics["periods"] = sorted(coverage.dropna().unique().tolist())
    return pd.DataFrame(records), diagnostics

def load_source() -> tuple[pd.DataFrame, list[dict]]:
    frames, diagnostics = [], []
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
    for kind, label in [
        ("region", "HIRA 의료행위별 시도별 건강보험 진료 통계"),
        ("specialty", "HIRA 의원급 표시과목별 행위 통계"),
        ("provider", "HIRA 의료행위별 의료기관 종별 건강보험 진료 통계"),
    ]:
        included_periods = set()
        for path in _find_source_files(kind):
            frame, diagnostic = _hira_to_standard(path, label, kind)
            new_periods = set(diagnostic["periods"]) - included_periods
            included_periods.update(new_periods)
            retained = frame[frame["period"].isin(new_periods)] if not frame.empty else frame
            diagnostic["included_periods"] = sorted(new_periods)
            diagnostic["included_observations"] = len(retained)
            diagnostics.append(diagnostic)
            if not retained.empty:
                frames.append(retained)
    frames = [f for f in frames if not f.empty]
    combined = pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame(columns=sorted(REQUIRED | set(OPTIONAL)))
    return combined, diagnostics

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
    out["value"] = pd.to_numeric(out["value"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    out = out.dropna(subset=["value"])
    out = out[(out["period"] != "") & (out["metric"] != "") & (out["source"] != "")]
    out = out.drop_duplicates()
    return out[["period", "region", "provider_type", "metric", "value", "unit", "source", "retrieved_at", "dimension"]]

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw, diagnostics = load_source()
    df = validate(raw)
    target = OUT_DIR / "observations.csv"
    df.to_csv(target, index=False, encoding="utf-8-sig")
    (OUT_DIR / "ingest_diagnostics.json").write_text(
        __import__("json").dumps({"rows": int(len(df)), "sources": diagnostics}, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print(f"저장 완료: {target} ({len(df)} rows)")
    for item in diagnostics:
        print(f"[{item['dimension']}] {item['file']}: {item['matched_rows']}/{item['source_rows']} rows, codes={item['matched_codes']}")
        if item["warning"]:
            print("경고:", item["warning"])
    if df.empty:
        print("유효한 도수치료 관측치가 없습니다. 원자료의 행위코드/행위명과 연도 범위를 확인해야 합니다.")

if __name__ == "__main__":
    main()
