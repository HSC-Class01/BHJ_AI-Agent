from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analysis import POLICY_DATE, period_to_month

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed" / "observations.csv"
REPORT = ROOT / "data" / "processed" / "agent_report.md"
DIAGNOSTICS = ROOT / "data" / "processed" / "ingest_diagnostics.json"

st.set_page_config(
    page_title="도수치료 관리급여 변화 분석",
    page_icon="📊",
    layout="wide",
)

st.title("도수치료 관리급여 변화 분석 AI Agent")
st.caption("건강보험심사평가원 공개 집계자료 기반 | 정책 기준일: 2026년 7월 1일")

st.info(
    "이 대시보드는 공개된 집계 통계를 탐색하기 위한 분석 도구입니다. "
    "청구금액은 환자 본인부담금과 같지 않으며, 관찰된 전후 차이만으로 정책의 인과효과를 판단할 수 없습니다."
)

if not DATA.exists():
    st.error("분석 데이터 파일을 찾을 수 없습니다. GitHub Actions에서 데이터 수집 작업을 먼저 실행해 주세요.")
    st.stop()

try:
    df = pd.read_csv(DATA, encoding="utf-8-sig")
except Exception as exc:
    st.error(f"분석 데이터 파일을 읽지 못했습니다: {exc}")
    st.stop()

required = {"period", "metric", "value", "dimension"}
missing = required - set(df.columns)
if missing:
    st.error("데이터 스키마가 예상과 다릅니다: " + ", ".join(sorted(missing)))
    st.stop()

df["value"] = pd.to_numeric(df["value"], errors="coerce")
df["period"] = df["period"].astype(str).str.strip()
df = df.dropna(subset=["value"])
df["month"] = df["period"].map(period_to_month)
df = df.dropna(subset=["month"])

if df.empty:
    st.warning("현재 표시할 수 있는 유효한 관측치가 없습니다.")
    st.stop()

df["phase"] = [
    "2026 연간(전환연도·전후분리불가)" if str(p).strip() == "2026"
    else ("정책 시행 전" if m < POLICY_DATE else "정책 시행 후")
    for p, m in zip(df["period"], df["month"])
]

periods = sorted(df["period"].dropna().unique().tolist())
dimensions = sorted(df["dimension"].dropna().astype(str).unique().tolist())
metrics = sorted(df["metric"].dropna().astype(str).unique().tolist())

with st.sidebar:
    st.header("분석 조건")
    selected_dimension = st.selectbox("자료 구분", dimensions)
    dimension_df = df[df["dimension"].astype(str) == selected_dimension].copy()
    selected_metric = st.selectbox("분석 지표", sorted(dimension_df["metric"].dropna().astype(str).unique()))
    metric_df = dimension_df[dimension_df["metric"].astype(str) == selected_metric].copy()

    category_column = None
    for candidate, label in [("region", "지역"), ("provider_type", "표시과목·기관종별")]:
        if candidate in metric_df and metric_df[candidate].fillna("").astype(str).str.strip().ne("").any():
            values = sorted(metric_df.loc[metric_df[candidate].fillna("").astype(str).str.strip().ne(""), candidate].astype(str).unique())
            choice = st.selectbox(label, ["전체"] + values)
            if choice != "전체":
                metric_df = metric_df[metric_df[candidate].astype(str) == choice]
            elif category_column is None:
                category_column = candidate

unit_values = metric_df["unit"].dropna().astype(str).unique().tolist() if "unit" in metric_df else []
unit_label = unit_values[0] if len(unit_values) == 1 else "단위는 원자료 확인"

min_period = min(periods)
max_period = max(periods)
k1, k2, k3 = st.columns(3)
k1.metric("현재 관측치", f"{len(metric_df):,}건")
k2.metric("자료 기준연도", f"{min_period} ~ {max_period}")
k3.metric("자료 구분", selected_dimension)

st.subheader("지표 추이 및 분포")
if metric_df["period"].nunique() > 1:
    trend = metric_df.groupby("period", as_index=False)["value"].sum()
    fig = px.line(
        trend, x="period", y="value", markers=True,
        labels={"period": "진료년도", "value": unit_label},
        title=f"{selected_metric} 연도별 합계",
    )
    st.plotly_chart(fig, use_container_width=True)
elif category_column and metric_df[category_column].fillna("").astype(str).str.strip().ne("").any():
    grouped = metric_df.groupby(category_column, as_index=False)["value"].sum().sort_values("value", ascending=False)
    fig = px.bar(
        grouped, x=category_column, y="value",
        labels={category_column: "구분", "value": unit_label},
        title=f"{selected_metric} 구분별 현황",
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.warning("현재 선택한 자료에는 기간 또는 세부 구분 비교에 필요한 관측치가 충분하지 않습니다.")

st.subheader("정책 시행 전후 데이터 상태")
before = metric_df.loc[metric_df["phase"] == "정책 시행 전", "value"]
after = metric_df.loc[metric_df["phase"] == "정책 시행 후", "value"]
transition = metric_df.loc[metric_df["phase"].str.startswith("2026"), "value"]
a, b, c = st.columns(3)
a.metric("시행 전 관측치 평균", f"{before.mean():,.2f}" if len(before) else "자료 없음")
b.metric("시행 후 관측치 평균", f"{after.mean():,.2f}" if len(after) else "자료 없음")
c.metric("2026 전환연도 관측치", f"{len(transition):,}" if len(transition) else "없음")

if not len(after):
    st.warning(
        "현재 저장된 자료에서는 정책 시행 후 관측치가 확인되지 않습니다. "
        "따라서 이 화면은 정책 효과를 추정하지 않으며, 시행 전 자료의 분포와 기준선을 확인하는 용도입니다."
    )

with st.expander("데이터 해석 시 반드시 확인할 점", expanded=True):
    st.markdown(
        """
        - **청구금액 ≠ 환자 본인부담금:** 환자가 실제로 낸 의료비를 계산하려면 별도의 본인부담 자료가 필요합니다.
        - **집계 차원 분리:** 지역별 통계와 의원급 표시과목별 통계는 모집단이 다르므로 서로 더하거나 직접 비교하지 않습니다.
        - **연간 자료의 한계:** 연간 통계는 정책 시행 연도 안에서 시행 전·후를 분리하기 어렵습니다.
        - **코드 변경 주의:** 비급여 코드 MX122와 관리급여 코드 KR001~KR006은 정의와 적용 범위를 확인한 뒤 별도로 해석해야 합니다.
        - **인과관계 주의:** 계절성, 환자 구성, 의료기관 구성 등 다른 요인을 통제하지 않은 전후 차이는 정책의 인과효과가 아닙니다.
        """
    )

st.subheader("원자료에서 변환된 관측치")
st.dataframe(
    metric_df.drop(columns=["month"], errors="ignore"),
    use_container_width=True,
    hide_index=True,
)
st.download_button(
    "현재 조회 결과 CSV 다운로드",
    data=metric_df.drop(columns=["month"], errors="ignore").to_csv(index=False).encode("utf-8-sig"),
    file_name=f"manual_therapy_{selected_dimension}_{selected_metric}.csv",
    mime="text/csv",
)

if DIAGNOSTICS.exists():
    with st.expander("데이터 수집 진단 정보"):
        try:
            diagnostics = json.loads(DIAGNOSTICS.read_text(encoding="utf-8"))
            st.json(diagnostics)
        except Exception as exc:
            st.caption(f"진단 파일을 읽지 못했습니다: {exc}")

if REPORT.exists():
    st.divider()
    st.subheader("AI Agent 분석 메모")
    st.markdown(REPORT.read_text(encoding="utf-8"))
