import time

import streamlit as st

MAX_PER_SESSION = 3     # analyses per visitor session
MAX_PER_DAY = 40        # analyses per day for all visitors together
MAX_PDF_MB = 2
MAX_JD_CHARS = 6000


def _get_secret(name, default=""):
    try:
        return str(st.secrets.get(name, default))
    except Exception:
        return default


@st.cache_resource
def _daily_counter():
    return {"day": time.strftime("%Y-%m-%d"), "count": 0}


def access_granted():
    """If an access code is set in Secrets, ask for it. If not, allow everyone."""
    code = _get_secret("APP_ACCESS_CODE")
    if not code:
        return True
    if st.session_state.get("unlocked"):
        return True
    entered = st.text_input("Access code", type="password")
    if entered:
        if entered == code:
            st.session_state["unlocked"] = True
            st.rerun()
        else:
            st.error("Wrong access code.")
    return False


def check_quota():
    """Return (allowed, message)."""
    if st.session_state.get("used", 0) >= MAX_PER_SESSION:
        return False, f"You have used your {MAX_PER_SESSION} analyses for this session."
    counter = _daily_counter()
    today = time.strftime("%Y-%m-%d")
    if counter["day"] != today:
        counter["day"] = today
        counter["count"] = 0
    if counter["count"] >= MAX_PER_DAY:
        return False, "The daily limit for this demo has been reached. Please try again tomorrow."
    return True, ""


def record_use():
    st.session_state["used"] = st.session_state.get("used", 0) + 1
    _daily_counter()["count"] += 1