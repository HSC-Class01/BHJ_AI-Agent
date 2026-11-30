from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed" / "observations.csv"
REPORT = ROOT / "data" / "processed" / "agent_report.md"

st.set_page_config(page_title="도수치료 정책 영향 분석 Agent", page_icon="📊", layout="wide")
st.title("도수치료 관리급여 변화 분석 AI Agent")
st.caption("환자 의료비 · 의료기관 운영 · 물리치료 시장 | 제도 전환 기준일: 2026년 7월 1일")

st.info("이 대시보드는 공개된 집계자료를 분석합니다. 데이터가 연결되기 전에는 실증 결과를 표시하지 않습니다.")
if not DATA.exists():
    st.warning("아직 분석 데이터가 없습니다. README와 docs/data_dictionary.md의 안내에 따라 공개 통계 CSV를 연결하세요.")
    st.subheader("분석할 핵심 질문")
    st.markdown("""
    - 관리급여 전환 전후 도수치료 이용량과 환자 부담은 어떻게 달라졌는가?
    - 의료기관 종별·지역별 공급과 진료 행태에는 어떤 차이가 나타나는가?
    - 물리치료 인력·고용 통계에서 시장 변화의 신호가 관찰되는가?
    - 관찰된 변화가 계절성이나 다른 요인으로 설명될 가능성은 없는가?
    """)
else:
    df = pd.read_csv(DATA)
    if df.empty:
        st.warning("CSV 파일은 연결됐지만 유효한 관측치가 없습니다.")
    else:
        metrics = sorted(df["metric"].dropna().unique().tolist())
        selected = st.selectbox("분석 지표", metrics)
        view = df[df["metric"] == selected].copy()
        st.metric("관측 데이터 수", f"{len(view):,}")
        if "period" in view and view["period"].nunique() > 1:
            trend = view.groupby("period", as_index=False)["value"].mean()
            fig = px.line(trend, x="period", y="value", markers=True, title=f"{selected} 기간별 평균")
            fig.add_vline(x="2026-07", line_dash="dash", annotation_text="관리급여 시행")
            st.plotly_chart(fig, use_container_width=True)
        c1, c2 = st.columns(2)
        before = view[view["period"].astype(str) < "2026-07"]["value"]
        after = view[view["period"].astype(str) >= "2026-07"]["value"]
        c1.metric("시행 전 평균", f"{before.mean():,.2f}" if len(before) else "자료 없음")
        c2.metric("시행 후 평균", f"{after.mean():,.2f}" if len(after) else "자료 없음")
        st.caption("기간 문자열 비교는 YYYY-MM 형식 자료를 전제로 합니다. 위 값은 기술통계이며 인과효과가 아닙니다.")
        st.dataframe(view, use_container_width=True)

if REPORT.exists():
    st.divider()
    st.subheader("AI Agent 분석 메모")
    st.markdown(REPORT.read_text(encoding="utf-8"))
