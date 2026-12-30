"""Main chat panel — scroll, show user msg first, then Thinking…"""
from __future__ import annotations
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from app.agent.context import set_force_transport_error
from app.agent.errors import user_facing_tool_error
from app.ui.modes.live_runner import run_live
from app.ui.modes.mock_runner import run_mock
from app.ui.styles import DANGER, JIRA_BLUE, WARN

_ASSETS = Path(__file__).resolve().parents[1] / "assets"
AVATAR_BOT = str(_ASSETS / "avatar_bot.png")
AVATAR_USER = str(_ASSETS / "avatar_user.png")


def _avatar_for(role: str) -> str:
    return AVATAR_USER if role == "user" else AVATAR_BOT


def _error_tip(mode: str, exc: BaseException) -> str:
    msg = str(exc).lower()
    if "connection" in msg or "connect" in msg or "8001" in msg:
        return "→ Start mock Jira: `uvicorn app.mock_jira:app --port 8001`"
    if mode == "Live" and ("api_key" in msg or "openai" in msg or "auth" in msg or "401" in msg):
        return "→ Check `.env`: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`"
    if mode == "Live" and ("timeout" in msg or "timed out" in msg):
        return "→ LLM/Jira timeout — retry or increase timeout; do not switch to Mock silently."
    if mode == "Live":
        return "→ Live failed as-is (no automatic Mock fallback)."
    return "→ Check Allowed Project and mock Jira `:8001`."


def _render_health_cards(metrics: dict) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f"<div class='ja-card ja-metric'><div class='ja-metric-label'>Total</div>"
            f"<div class='ja-metric-value' style='color:{JIRA_BLUE}'>{metrics['total']}</div></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"<div class='ja-card ja-metric'><div class='ja-metric-label'>Overdue</div>"
            f"<div class='ja-metric-value' style='color:{WARN}'>{metrics['overdue']}</div></div>",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"<div class='ja-card ja-metric'><div class='ja-metric-label'>Blocked</div>"
            f"<div class='ja-metric-value' style='color:{DANGER}'>{metrics['blocked']}</div></div>",
            unsafe_allow_html=True,
        )


def _apply_result(result: dict) -> None:
    st.session_state.last_traces = result.get("traces") or []
    st.session_state.last_evidence = result.get("evidence")
    st.session_state.last_events = result.get("events") or []
    st.session_state.last_usage = [t for t in st.session_state.last_traces if t.get("kind") == "llm_usage"]
    st.session_state.last_health_metrics = result.get("health_metrics")
    st.session_state.last_error = result.get("error")


def queue_user_prompt(prompt: str) -> None:
    """Hiện tin user trước; agent chạy sau 1–2 lượt Streamlit (có Thinking…)."""
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.run_queue = prompt
    st.session_state.agent_busy = True
    st.session_state.thinking_painted = False
    st.session_state.agent_status = None
    st.session_state.last_error = None


def _scenario_id_for_ui(mode: str) -> str:
    """Map demo label → id ổn định (không dùng tên hiển thị thô)."""
    demo = st.session_state.get("demo_scenario") or "Freeform"
    slug = (
        str(demo)
        .strip()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("-", "_")
    )
    return f"UI-{mode}-{slug}"


def _execute_queued_prompt(prompt: str) -> None:
    mode = st.session_state.execution_mode
    allowed = st.session_state.allowed_project
    scenario_id = _scenario_id_for_ui(mode)
    token = st.session_state.get("delivery_token")
    demo = st.session_state.get("demo_scenario")
    set_force_transport_error(demo == "API Failure")
    try:
        if mode == "Live":
            result = run_live(prompt, allowed_project=allowed, scenario_id=scenario_id, token=token)
        else:
            result = run_mock(prompt, allowed_project=allowed, scenario_id=scenario_id)
    except Exception as e:
        tip = "" if token else _error_tip(mode, e)
        safe = "The sprint analysis request failed. Check the API and try again." if token else user_facing_tool_error(e)
        st.session_state.messages.append(
            {"role": "assistant", "content": f"**Error ({mode} Mode):** {safe}\n\n{tip}"}
        )
        st.session_state.last_error = safe
        st.session_state.last_traces = []
        st.session_state.last_events = []
        st.session_state.last_evidence = None
        st.session_state.last_usage = []
        st.session_state.last_health_metrics = None
        return
    finally:
        set_force_transport_error(False)

    _apply_result(result)
    st.session_state.messages.append({"role": "assistant", "content": result["final_text"]})


def _typing_indicator_html(status: str | None) -> str:
    label = status or "Thinking…"
    return (
        '<div class="ja-typing">'
        '<div class="ja-typing-dots"><span></span><span></span><span></span></div>'
        f'<span class="ja-typing-label">{label}</span>'
        "</div>"
    )


def render_chat_panel() -> None:
    st.markdown('<p class="ja-panel-title">AI Assistant</p>', unsafe_allow_html=True)

    chat_box = st.container(height=480, border=True)
    with chat_box:
        if not st.session_state.messages:
            st.markdown(
                '<div class="ja-card"><p class="ja-placeholder">'
                "Chọn <b>Mock</b> hoặc <b>Live</b>, scenario rồi <b>Run scenario</b>, "
                "hoặc gõ câu hỏi. Cần mock Jira <code>:8001</code>."
                "</p></div>",
                unsafe_allow_html=True,
            )
        for i, msg in enumerate(st.session_state.messages):
            with st.chat_message(msg["role"], avatar=_avatar_for(msg["role"])):
                st.markdown(msg["content"])
                if (
                    msg["role"] == "assistant"
                    and i == len(st.session_state.messages) - 1
                    and st.session_state.get("last_health_metrics")
                    and not st.session_state.get("agent_busy")
                ):
                    st.caption("Sprint metrics from Python evidence (not LLM text)")
                    _render_health_cards(st.session_state.last_health_metrics)

        # Chỉ 1 indicator: typing dots trong khung chat (không dùng st.spinner ở dưới).
        if st.session_state.get("agent_busy"):
            with st.chat_message("assistant", avatar=AVATAR_BOT):
                st.markdown(
                    _typing_indicator_html(st.session_state.get("agent_status")),
                    unsafe_allow_html=True,
                )

        # Scroll khung chat xuống tin / Thinking mới nhất.
        if st.session_state.messages or st.session_state.get("agent_busy"):
            components.html(
                """
<script>
(function () {
  const doc = window.parent.document;
  const boxes = doc.querySelectorAll('[data-testid="stVerticalBlockBorderWrapper"]');
  for (const box of boxes) {
    const scrollables = box.querySelectorAll('div');
    for (const n of scrollables) {
      if (n.scrollHeight > n.clientHeight + 24) {
        n.scrollTop = n.scrollHeight;
      }
    }
  }
})();
</script>
                """,
                height=0,
            )

    # Lỗi chỉ hiện trong bubble chat (không banner st.error trùng).

    # 1) Paint user + Thinking trong chat → 2) rồi mới gọi agent (không spinner ngoài khung)
    if st.session_state.get("run_queue"):
        if not st.session_state.get("thinking_painted"):
            st.session_state.thinking_painted = True
            st.rerun()
        prompt = st.session_state.run_queue
        st.session_state.run_queue = None
        _execute_queued_prompt(prompt)
        st.session_state.agent_busy = False
        st.session_state.agent_status = None
        st.session_state.thinking_painted = False
        st.rerun()

    prompt = st.chat_input(
        "Ask Jira Agent...",
        disabled=bool(st.session_state.get("agent_busy")),
    )
    if prompt:
        queue_user_prompt(prompt)
        st.rerun()
