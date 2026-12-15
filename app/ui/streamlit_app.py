"""
Jira AI Agent — Streamlit Playground (P0 skeleton).

  uvicorn app.mock_jira:app --reload --port 8001
  streamlit run app/ui/streamlit_app.py
"""
from __future__ import annotations
from pathlib import Path
import sys

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

import streamlit as st

from app.ui.components.chat_panel import render_chat_panel
from app.ui.components.header import render_header
from app.ui.components.inspector import render_inspector
from app.ui.components.sidebar import render_sidebar
from app.ui.state import init_state
from app.ui.styles import inject_css

st.set_page_config(
    page_title="Jira AI Assistant · W5",
    page_icon="🟦",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_state()
st.markdown(inject_css(), unsafe_allow_html=True)
render_header()

# Scenario → xếp hàng + rerun để paint tin user trước khi agent chạy.
if st.session_state.get("pending_prompt"):
    from app.ui.components.chat_panel import queue_user_prompt

    prompt = st.session_state.pending_prompt
    st.session_state.pending_prompt = None
    queue_user_prompt(prompt)
    st.rerun()

left, main, right = st.columns([0.22, 0.45, 0.33], gap="medium")
with left:
    render_sidebar()
with main:
    render_chat_panel()
with right:
    render_inspector()

st.caption(
    "Mock = no LLM · Live = Agents SDK · Docs: evidence/w5/UI_README.md"
)
