"""HTTP client for authenticated Streamlit views."""
import os

import httpx
import streamlit as st

from app.report_auth import ReportActor


def delivery_request(method, path, token, *, timeout=120.0, **kwargs) -> httpx.Response:
    base = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
    return httpx.request(method, base + path, headers={"Authorization": f"Bearer {token}"},
                         timeout=timeout, **kwargs)


def require_session() -> ReportActor:
    if st.session_state.get("delivery_token") and st.sidebar.button("Sign out"):
        st.session_state.clear()
        st.rerun()

    token = st.session_state.get("delivery_token")
    if not token:
        with st.form("delivery_sign_in"):
            token = st.text_input("Delivery Assistant access token", type="password")
            submitted = st.form_submit_button("Sign in")
        if not submitted:
            st.stop()

    try:
        response = delivery_request("GET", "/session", token, timeout=10)
        response.raise_for_status()
    except httpx.HTTPStatusError:
        st.session_state.pop("delivery_token", None)
        st.error("The access token is invalid. Sign in with a current token.")
        st.button("Back to sign in")
        st.stop()
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
        st.stop()

    if "delivery_token" not in st.session_state:
        st.session_state.clear()
        st.session_state.delivery_token = token
        st.rerun()
    session = response.json()
    return ReportActor(session["project_id"], session["role"], session["actor_id"])
