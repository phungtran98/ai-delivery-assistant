"""Top header — brand + mode badge + connection status."""
from __future__ import annotations
import streamlit as st
from app.ui.connection import status_label


def render_header() -> None:
    mode = st.session_state.get("execution_mode", "Mock")
    label, kind = status_label(mode)
    badge_class = {"ok": "ja-badge", "warn": "ja-badge ja-badge-warn", "err": "ja-badge ja-badge-err"}[kind]
    st.markdown(
        f"""
<div class="ja-header">
  <div class="ja-brand">
    <div class="ja-logo">JA</div>
    <div>
      <p class="ja-title">Jira AI Assistant</p>
      <p class="ja-sub">Agent Playground / W5 · JiraSprintAnalyst</p>
    </div>
  </div>
  <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap;justify-content:flex-end;">
    <span class="ja-badge">{mode} Mode</span>
    <span class="{badge_class}">{label}</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
