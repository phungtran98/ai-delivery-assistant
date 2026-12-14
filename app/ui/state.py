"""Session state defaults for Agent Playground (P0 skeleton)."""
from __future__ import annotations
import streamlit as st

DEFAULTS = {
    "execution_mode": "Mock",
    "allowed_project": "ALPHA",
    "demo_scenario": "Sprint Health",
    "messages": [],
    "last_traces": [],
    "last_events": [],
    "last_evidence": None,
    "last_usage": [],
    "last_health_metrics": None,
    "last_error": None,
    "pending_prompt": None,
    "run_queue": None,
    "agent_busy": False,
    "agent_status": None,
    "thinking_painted": False,
    "inspector_tab": "Trace",
}


def init_state() -> None:
    for key, value in DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value if not isinstance(value, list) else list(value)


def clear_conversation() -> None:
    st.session_state.messages = []
    st.session_state.last_traces = []
    st.session_state.last_events = []
    st.session_state.last_evidence = None
    st.session_state.last_usage = []
    st.session_state.last_health_metrics = None
    st.session_state.last_error = None
    st.session_state.pending_prompt = None
    st.session_state.run_queue = None
    st.session_state.agent_busy = False
    st.session_state.agent_status = None
    st.session_state.thinking_painted = False
