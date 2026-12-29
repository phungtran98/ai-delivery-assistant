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
    "Missing Issue",
    "API Failure",
)


def render_sidebar(*, local_demo=True) -> None:
    st.markdown('<p class="ja-panel-title">Workspace</p>', unsafe_allow_html=True)
    if local_demo:
        st.session_state.execution_mode = st.radio(
            "Mode", options=["Mock", "Live"],
            index=0 if st.session_state.execution_mode == "Mock" else 1,
            horizontal=True, label_visibility="collapsed",
        )
        st.session_state.allowed_project = st.selectbox(
            "Allowed project", options=["ALPHA", "BETA", "GAMMA"],
            index=["ALPHA", "BETA", "GAMMA"].index(st.session_state.allowed_project),
        )
        if st.session_state.execution_mode == "Mock":
            st.caption("Mock LLM · $0")
        else:
            st.caption(f"`{os.environ.get('OPENAI_MODEL', '(not set)')}` · live cost")
    else:
        st.caption(f"Project {st.session_state.allowed_project}")

    st.markdown('<p class="ja-panel-title">Tools</p>', unsafe_allow_html=True)
    chips = " ".join(f'<span class="ja-chip"><code>{name}</code></span>' for name in TOOLS)
    st.markdown(f'<div class="ja-chip-row">{chips}</div>', unsafe_allow_html=True)

    st.markdown('<p class="ja-panel-title">Scenario</p>', unsafe_allow_html=True)
    available = SCENARIOS if local_demo else SCENARIOS[:3]
    if st.session_state.demo_scenario not in available:
        st.session_state.demo_scenario = available[0]
    st.selectbox(
        "Scenario",
        options=available,
        key="demo_scenario",
        label_visibility="collapsed",
    )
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

    if st.button("Clear chat", use_container_width=True):
        clear_conversation()
        st.rerun()
