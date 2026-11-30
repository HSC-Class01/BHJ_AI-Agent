"""Download current HIRA annual aggregate datasets from the public data portal API.

Requires DATA_GO_KR_SERVICE_KEY (GitHub Actions secret). If it is absent, the
workflow deliberately keeps using the CSV files already stored in data/raw.
"""
from __future__ import annotations
import os
import time
from pathlib import Path
from typing import Any
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PER_PAGE = 1000
MAX_PAGES = 1000
DATASETS = {
    "hira_by_region.csv": (
        "https://api.odcloud.kr/api/15051060/v1/uddi:8c1b81b7-9e41-4268-87cb-e9cba2f583fd_201912181954",
        "HIRA 지역별 의료행위 통계",
    ),
    "hira_by_specialty.csv": (
        "https://api.odcloud.kr/api/15055563/v1/uddi:2f69a8ca-05b0-4589-9f46-d880d9190bd7_201912200951",
        "HIRA 의원급 표시과목별 행위 통계",
    ),
}

def extract_records(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], int | None]:
    if not isinstance(payload, dict):
        raise ValueError("공공데이터 API 응답이 JSON 객체가 아닙니다.")
    rows = payload.get("data")
    if not isinstance(rows, list):
        message = payload.get("message") or payload.get("errMsg") or payload
        raise ValueError(f"공공데이터 API 응답에 data 배열이 없습니다: {message}")
    total = payload.get("totalCount")
    try:
        total_count = int(total) if total is not None else None
    except (TypeError, ValueError):
        total_count = None
    return rows, total_count

def fetch_dataset(url: str, service_key: str, session: requests.Session | None = None) -> pd.DataFrame:
    client = session or requests.Session()
    collected: list[dict[str, Any]] = []
    total_count: int | None = None
    for page in range(1, MAX_PAGES + 1):
        params = {"serviceKey": service_key, "page": page, "perPage": PER_PAGE, "returnType": "JSON"}
        response = None
        for attempt in range(4):
            try:
                candidate = client.get(url, params=params, timeout=90)
                if candidate.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                candidate.raise_for_status()
                response = candidate
                break
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        if response is None:
            raise RuntimeError("HIRA API 요청을 완료하지 못했습니다.")
        rows, reported_total = extract_records(response.json())
        if total_count is None:
            total_count = reported_total
        if not rows:
            break
        collected.extend(rows)
        if total_count is not None and len(collected) >= total_count:
            break
        if len(rows) < PER_PAGE:
            break
    else:
        raise RuntimeError(f"페이지 수가 {MAX_PAGES}를 초과했습니다. API 응답을 확인하세요.")
    if not collected:
        raise ValueError("API에서 데이터가 0건 반환되어 기존 원본 파일을 유지합니다.")
    if total_count is not None and len(collected) < total_count:
        raise RuntimeError(f"API 페이지 수집이 불완전합니다: {len(collected):,}/{total_count:,}. 기존 원본 파일을 덮어쓰지 않습니다.")
    return pd.DataFrame(collected)

def main() -> None:
    service_key = os.getenv("DATA_GO_KR_SERVICE_KEY", "").strip()
    if not service_key:
        print("DATA_GO_KR_SERVICE_KEY가 설정되지 않았습니다. 기존 data/raw CSV를 사용합니다.")
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (url, label) in DATASETS.items():
        frame = fetch_dataset(url, service_key)
        target = RAW_DIR / filename
        temp = target.with_suffix(".csv.tmp")
        frame.to_csv(temp, index=False, encoding="utf-8-sig")
        temp.replace(target)
        print(f"{label}: {len(frame):,}행 수집 → {target.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
