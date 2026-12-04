from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src.dashboard import render_dashboard

st.set_page_config(page_title="도수치료 건강보험 청구 현황", layout="wide")
components.html(render_dashboard(), height=1200, scrolling=True)

report = Path(__file__).resolve().parent / "data" / "processed" / "agent_report.md"
if report.is_file():
    with st.expander("AI Agent 분석 메모"):
        st.markdown(report.read_text(encoding="utf-8"))
