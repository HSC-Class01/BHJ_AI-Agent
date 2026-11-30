from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
from src.analysis import period_to_month, POLICY_DATE

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed" / "observations.csv"
REPORT = ROOT / "data" / "processed" / "agent_report.md"

st.set_page_config(page_title="도수치료 정책 영향 분석 Agent", page_icon="📊", layout="wide")
st.title("도수치료 관리급여 변화 분석 AI Agent")
st.caption("환자 의료비 · 의료기관 운영 · 물리치료 시장 | 제도 전환 기준일: 2026년 7월 1일")

st.info("현재 연결된 자료는 2025년 연간 도수치료(MX122) 기준선입니다. 2026년 7월 제도 시행 후 자료는 아직 포함되지 않았으며, 청구금액은 환자 실부담금과 다릅니다.")
if not DATA.exists():
    st.warning("아직 분석 데이터가 없습니다. docs/data_sources.md의 안내에 따라 HIRA CSV 원자료를 data/raw/에 업로드하세요.")
    st.subheader("분석할 핵심 질문")
    st.markdown("""
    - 관리급여 전환 전후 도수치료 이용량과 청구금액은 어떻게 달라졌는가?
    - 지역 및 의원급 표시과목별로 어떤 차이가 관찰되는가?
    - 의료기관 공급과 물리치료 인력 통계에서 시장 변화의 신호가 나타나는가?
    - 관찰된 변화가 계절성이나 다른 요인으로 설명될 가능성은 없는가?
    """)
else:
    df = pd.read_csv(DATA)
    if df.empty:
        st.warning("CSV 파일은 연결됐지만 유효한 관측치가 없습니다.")
    else:
        df["month"] = df["period"].astype(str).map(period_to_month)
        df = df.dropna(subset=["month"])
        df["phase"] = [
            "transition_year_unclassified" if str(p).strip() == "2026"
            else ("before" if m < POLICY_DATE else "from_policy")
            for p, m in zip(df["period"], df["month"])
        ]
        dimension_options = sorted(df["dimension"].dropna().unique().tolist()) if "dimension" in df else []
        if dimension_options:
            selected_dimension = st.selectbox("자료 구분", dimension_options)
            df = df[df["dimension"] == selected_dimension]
        metric_options = sorted(df["metric"].dropna().unique().tolist())
        selected = st.selectbox("분석 지표", metric_options)
        view = df[df["metric"] == selected].copy()

        filter_cols = st.columns(2)
        if "region" in view and view["region"].fillna("").astype(str).str.strip().ne("").any():
            options = ["전체"] + sorted(view.loc[view["region"].fillna("").astype(str).str.strip().ne(""), "region"].astype(str).unique().tolist())
            region = filter_cols[0].selectbox("지역", options)
            if region != "전체":
                view = view[view["region"].astype(str) == region]
        if "provider_type" in view and view["provider_type"].fillna("").astype(str).str.strip().ne("").any():
            options = ["전체"] + sorted(view.loc[view["provider_type"].fillna("").astype(str).str.strip().ne(""), "provider_type"].astype(str).unique().tolist())
            provider = filter_cols[1].selectbox("기관 종별 / 표시과목", options)
            if provider != "전체":
                view = view[view["provider_type"].astype(str) == provider]

        st.metric("관측 데이터 수", f"{len(view):,}")
        trend = view.groupby("period", as_index=False)["value"].sum() if selected in ["patients", "claim_cases", "procedure_volume", "claimed_amount"] else view.groupby("period", as_index=False)["value"].mean()
        if len(trend) > 1:
            fig = px.line(trend, x="period", y="value", markers=True, title=f"{selected} 기간별 합계")
            fig.add_vline(x="2026-07", line_dash="dash", annotation_text="관리급여 시행")
            st.plotly_chart(fig, use_container_width=True)
        st.subheader("시행 전후 비교")
        c1, c2, c3 = st.columns(3)
        before = view.loc[view["phase"] == "before", "value"]
        after = view.loc[view["phase"] == "from_policy", "value"]
        transition = view.loc[view["phase"] == "transition_year_unclassified", "value"]
        c1.metric("시행 전 평균", f"{before.mean():,.2f}" if len(before) else "자료 없음")
        c2.metric("시행 후 평균", f"{after.mean():,.2f}" if len(after) else "자료 없음")
        c3.metric("2026 전환연도 관측치", f"{len(transition):,}" if len(transition) else "없음")
        st.caption("현재 데이터는 2025년 연간 시행 전 기준선입니다. 시행 후 데이터가 없어 정책 전후 효과를 판단할 수 없습니다. 청구금액은 환자 실부담금이 아니며, 이 비교는 인과효과 분석이 아닙니다.")
        st.dataframe(view.drop(columns=["month"], errors="ignore"), use_container_width=True)

if REPORT.exists():
    st.divider()
    st.subheader("AI Agent 분석 메모")
    st.markdown(REPORT.read_text(encoding="utf-8"))
