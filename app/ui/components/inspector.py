"""Right Agent Inspector — Trace / Args / Evidence / Usage / Logs."""
from __future__ import annotations
import json
from pathlib import Path

import streamlit as st
from app.agent.trace import format_llm_usage_report

TRACE_LOG_PATH = Path(__file__).resolve().parents[3] / "evidence/w5/w5_tool_traces.jsonl"


def _load_jsonl(path: Path, limit: int = 200) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows[-limit:]


def render_inspector() -> None:
    st.markdown('<p class="ja-panel-title">Agent Inspector</p>', unsafe_allow_html=True)
    tab_trace, tab_args, tab_evidence, tab_usage, tab_logs = st.tabs(
        ["Trace", "Args", "Evidence", "Usage", "Logs"]
    )

    events = st.session_state.get("last_events") or []
    traces = st.session_state.get("last_traces") or []
    tool_rows = [t for t in traces if t.get("kind") == "tool"]
    usage_rows = st.session_state.get("last_usage") or [
        t for t in traces if t.get("kind") == "llm_usage"
    ]
    evidence = st.session_state.get("last_evidence")

    with tab_trace:
        if not events:
            st.caption("No execution yet.")
        for ev in events:
            icon = "✅" if ev.get("ok") else "❌"
            st.markdown(f"{icon} **{ev['step']}**  \n{ev.get('detail') or ''}")

    with tab_args:
        if not tool_rows:
            st.caption("No tool calls.")
        for t in tool_rows:
            st.markdown(f"**{t.get('tool_name')}** · HTTP `{t.get('http_status')}` · ok={t.get('ok')}")
            st.json(t.get("arguments") or {})
            if t.get("error"):
                st.warning(t["error"])

    with tab_evidence:
        if evidence is None:
            st.caption("No sprint evidence for this turn.")
        else:
            st.json(evidence)
            st.download_button(
                "Download evidence JSON",
                data=json.dumps(evidence, ensure_ascii=False, indent=2),
                file_name="evidence.json",
                mime="application/json",
            )

    with tab_usage:
        if not usage_rows:
            st.caption("No usage yet.")
        for u in usage_rows:
            st.code(format_llm_usage_report(u), language=None)
            if u.get("simulated"):
                st.caption("Simulated metrics (Mock Mode) — LLM API cost $0.00")
            else:
                st.caption("Actual metrics (Live Mode)")

    with tab_logs:
        st.caption(f"File: `evidence/w5/w5_tool_traces.jsonl`")
        c1, c2 = st.columns(2)
        with c1:
            load_file = st.button("Load log file", use_container_width=True)
        with c2:
            load_session = st.button("Show this turn", use_container_width=True)

        if load_file:
            st.session_state.log_view = _load_jsonl(TRACE_LOG_PATH)
            st.session_state.log_view_source = "file"
        if load_session:
            st.session_state.log_view = list(traces)
            st.session_state.log_view_source = "session"

        rows = st.session_state.get("log_view")
        if rows is None:
            st.caption("Bấm **Load log file** hoặc **Show this turn**.")
        elif not rows:
            st.warning("Log trống — chạy agent hoặc `python scripts/run_agent_one.py`.")
        else:
            src = st.session_state.get("log_view_source", "")
            st.caption(f"{len(rows)} dòng · source={src}")
            kinds = sorted({r.get("kind") or "unknown" for r in rows})
            pick = st.multiselect("Filter kind", options=kinds, default=kinds)
            filtered = [r for r in rows if (r.get("kind") or "unknown") in pick]
            scenarios = sorted({r.get("scenario_id") for r in filtered if r.get("scenario_id")})
            if scenarios:
                sc = st.selectbox("Filter scenario_id", options=["(all)"] + scenarios)
                if sc != "(all)":
                    filtered = [r for r in filtered if r.get("scenario_id") == sc]
            st.json(filtered)
            st.download_button(
                "Download filtered JSON",
                data=json.dumps(filtered, ensure_ascii=False, indent=2),
                file_name="w5_logs_filtered.json",
                mime="application/json",
            )
