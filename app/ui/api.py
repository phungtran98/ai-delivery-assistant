"""HTTP client for authenticated Streamlit views."""
import os

import httpx
import streamlit as st

from app.report_auth import ReportActor


def delivery_request(method, path, token, *, timeout=120.0, **kwargs) -> httpx.Response:
    base = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
    return httpx.request(method, base + path, headers={"Authorization": f"Bearer {token}"},
                         timeout=timeout, **kwargs)


def _render_sign_in_panel() -> None:
    st.markdown('<p class="ja-panel-title">Sign in</p>', unsafe_allow_html=True)
    st.caption("Use your project username and password. The session token stays in memory only.")
    with st.form("delivery_sign_in"):
        username = st.text_input("Username", max_chars=64)
        password = st.text_input("Password", type="password", max_chars=128)
        submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
    if not submitted:
        st.stop()
    username = username.strip()
    if len(username) < 3 or len(password) < 8:
        st.error("Enter a valid username (3+ characters) and password (8+ characters).")
        st.stop()
    try:
        base = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
        response = httpx.post(
            base + "/auth/sign-in",
            json={"username": username, "password": password},
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        if err.response.status_code == 401:
            st.error("Username or password is incorrect.")
        elif err.response.status_code == 422:
            st.error("Check the username and password format.")
        else:
            st.error("Sign-in failed. Try again or contact your administrator.")
        st.stop()
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
        st.stop()
    body = response.json()
    st.session_state.clear()
    st.session_state.delivery_token = body["access_token"]
    st.rerun()


def require_session() -> ReportActor:
    if st.session_state.get("delivery_token") and st.sidebar.button("Sign out"):
        st.session_state.clear()
        st.rerun()

    token = st.session_state.get("delivery_token")
    if not token:
        panel = st.columns([1.35, 1, 1.35], gap="large")[1]
        with panel:
            with st.container(border=True):
                _render_sign_in_panel()
        st.stop()
    try:
        response = delivery_request("GET", "/session", token, timeout=10)
        response.raise_for_status()
    except httpx.HTTPStatusError:
        st.session_state.pop("delivery_token", None)
        st.error("Your session expired. Sign in again.")
        st.stop()
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
        st.stop()
    session = response.json()
    return ReportActor(session["project_id"], session["role"], session["actor_id"])