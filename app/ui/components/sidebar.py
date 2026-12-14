"""Left configuration panel + scenario runner."""
from __future__ import annotations
import os
import streamlit as st
from app.ui.scenarios import SCENARIO_HELP, prompt_for_scenario
from app.ui.state import clear_conversation

TOOLS = ("get_project_info", "get_sprint_issues", "get_issue_details")
SCENARIOS = (
    "Project Overview",
    "Sprint Health",
    "Issue Details",
    "Unauthorized Access",
    "Invalid Arguments",
    "API Failure",
)


def render_sidebar() -> None:
    st.markdown('<p class="ja-panel-title">Workspace</p>', unsafe_allow_html=True)
    st.session_state.execution_mode = st.radio(
        "Execution Mode",
        options=["Mock", "Live"],
        index=0 if st.session_state.execution_mode == "Mock" else 1,
        horizontal=True,
    )
    st.session_state.allowed_project = st.selectbox(
        "Allowed Project",
        options=["ALPHA", "BETA", "GAMMA"],
        index=["ALPHA", "BETA", "GAMMA"].index(st.session_state.allowed_project),
        help="Teaching mock: sets X-Allowed-Project. Not production auth.",
    )
    if st.session_state.execution_mode == "Mock":
        st.caption("Model: Mock LLM (no API calls) · cost $0 simulated")
    else:
        st.caption(f"Model: `{os.environ.get('OPENAI_MODEL', '(not set)')}` · real tokens/cost")

    st.markdown('<p class="ja-panel-title">Available Tools</p>', unsafe_allow_html=True)
    for name in TOOLS:
        st.markdown(f"- `{name}`")

    st.markdown('<p class="ja-panel-title">Demo Scenarios</p>', unsafe_allow_html=True)
    st.radio("Scenario", options=SCENARIOS, key="demo_scenario", label_visibility="collapsed")
    help_text = SCENARIO_HELP.get(st.session_state.demo_scenario, "")
    if help_text:
        st.caption(help_text)

    if st.button("Run scenario", type="primary", use_container_width=True):
        prompt = prompt_for_scenario(
            st.session_state.demo_scenario, st.session_state.allowed_project
        )
        st.session_state.pending_prompt = prompt
        st.session_state.last_error = None
        st.rerun()

    if st.button("Clear Conversation", use_container_width=True):
        clear_conversation()
        st.rerun()
