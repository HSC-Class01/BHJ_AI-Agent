"""규칙 기반 분석 요약 에이전트. 데이터 근거가 없는 전망은 생성하지 않습니다."""
from __future__ import annotations
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "data" / "processed" / "summary.json"
REPORT = ROOT / "data" / "processed" / "agent_report.md"

def generate(summary: dict) -> str:
    lines = ["# 도수치료 관리급여 변화 분석 리포트", "", "## 분석 범위",
             "- 제도 기준 전환 시점: 2026년 7월",
             "- 분석 방식: 공개 집계자료의 기술통계 비교",
             ""]
    if summary.get("status") != "ok":
        lines += ["## 데이터 상태", "아직 검증된 관측 데이터가 없습니다. 공공기관의 집계자료를 연결한 뒤 분석을 실행하세요.", ""]
    else:
        lines += [f"- 분석 관측치: {summary.get('rows', 0):,}개",
                  f"- 데이터 기간: {summary.get('period_min')} ~ {summary.get('period_max')}", "",
                  "## 지표별 시행 전후 요약"]
        metrics = summary.get("metrics", [])
        for metric in sorted({x["metric"] for x in metrics}):
            lines.append(f"### {metric}")
            for phase in ("before", "from_policy"):
                item = next((x for x in metrics if x["metric"] == metric and x["phase"] == phase), None)
                if item:
                    label = "시행 전" if phase == "before" else "시행 후"
                    lines.append(f"- {label}: 평균 {item['mean']:,.2f}, 합계 {item['sum']:,.2f} {item.get('unit','')} (관측 {item['count']}개)")
                else:
                    lines.append(f"- {'시행 전' if phase == 'before' else '시행 후'}: 데이터 없음")
            lines.append("")
    lines += ["## 해석상 유의점",
              "- 시행 전후의 차이는 정책 외 요인(계절성, 환자 구성, 의료기관 구성, 다른 제도 변화)의 영향을 포함할 수 있습니다.",
              "- 공개 통계의 정의와 집계 기준이 바뀌었는지 확인해야 합니다.",
              "- 물리치료사 고용 효과는 관련 인력·고용 통계가 확보되기 전까지 판단하지 않습니다.",
              "- 자료가 충분해지면 월별 추세, 기관 종별·지역별 차이, 비교집단을 활용한 추가 분석이 필요합니다.", ""]
    return "\n".join(lines)

def main() -> None:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8")) if SUMMARY.exists() else {"status":"no_data"}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(generate(summary), encoding="utf-8")
    print(f"에이전트 리포트 저장: {REPORT}")

if __name__ == "__main__":
    main()
