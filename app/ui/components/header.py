"""Top header — brand + mode badge + connection status."""
from __future__ import annotations
import base64
from pathlib import Path

import streamlit as st
from app.ui.connection import status_label

_BOT = Path(__file__).resolve().parents[1] / "assets" / "avatar_bot.png"


def _bot_data_uri() -> str:
    raw = _BOT.read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def render_header(*, subtitle: str = "W5 Agent Playground · JiraSprintAnalyst") -> None:
    mode = st.session_state.get("execution_mode", "Mock")
    label, kind = ("Signed in", "ok") if st.session_state.get("delivery_token") else status_label(mode)
    badge_class = {
        "ok": "ja-badge",
        "warn": "ja-badge ja-badge-warn",
        "err": "ja-badge ja-badge-err",
    }[kind]
    logo = _bot_data_uri()
    st.markdown(
        f"""
<div class="ja-header">
  <div class="ja-brand">
    <img class="ja-logo-img" src="{logo}" alt="Jira AI Assistant" width="48" height="48" />
    <div>
      <p class="ja-title">AI Delivery Assistant</p>
      <p class="ja-sub">{subtitle}</p>
    </div>
  </div>
  <div class="ja-header-badges">
    <span class="ja-badge">{mode} Mode</span>
    <span class="{badge_class}">{label}</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
