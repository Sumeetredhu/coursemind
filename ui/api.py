"""Everything the UI needs from the outside world: Supabase login and the CourseMind backend.

The login token is kept in st.session_state, which Streamlit keeps separately for every
browser tab. Every request to the backend sends it as "Authorization: Bearer <token>".
"""

import json
import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")

# Making notes, quizzes and viva questions waits on Gemini, which can take a while.
TIMEOUT = 180


class ApiError(Exception):
    """A problem worth showing to the student as it is."""


# ---------- Login (Supabase Auth REST API) ----------


def _auth(path, body):
    try:
        res = httpx.post(f"{SUPABASE_URL}/auth/v1/{path}", headers={"apikey": SUPABASE_KEY}, json=body, timeout=20)
    except httpx.HTTPError:
        raise ApiError("Can't reach Supabase. Check SUPABASE_URL in ui/.env.")
    data = res.json() if res.content else {}
    if res.status_code >= 400:
        raise ApiError(data.get("msg") or data.get("error_description") or data.get("message") or "Login failed")
    return data


def _keep(session):
    st.session_state.token = session["access_token"]
    st.session_state.refresh_token = session["refresh_token"]
    st.session_state.email = session["user"]["email"]


def signed_in():
    return "token" in st.session_state


def sign_in(email, password):
    _keep(_auth("token?grant_type=password", {"email": email.strip(), "password": password}))


def sign_up(email, password):
    data = _auth("signup", {"email": email.strip(), "password": password})
    if "access_token" not in data:
        raise ApiError("Account made, but Supabase wants the email confirmed first. Confirm it, then sign in.")
    _keep(data)


def sign_out():
    st.session_state.clear()


def _refresh():
    """Login tokens last an hour. Swap the refresh token for a new one instead of logging out."""
    refresh_token = st.session_state.get("refresh_token")
    if not refresh_token:
        return False
    try:
        _keep(_auth("token?grant_type=refresh_token", {"refresh_token": refresh_token}))
        return True
    except ApiError:
        return False


# ---------- Backend ----------


def _headers():
    return {"Authorization": f"Bearer {st.session_state.get('token', '')}"}


def _detail(res):
    try:
        detail = res.json().get("detail")
    except ValueError:
        detail = None
    return detail if isinstance(detail, str) else f"Something went wrong ({res.status_code})"


def _send(method, path, **kwargs):
    for attempt in range(2):
        try:
            res = httpx.request(method, f"{API_URL}/api{path}", headers=_headers(), timeout=TIMEOUT, **kwargs)
        except httpx.HTTPError:
            raise ApiError("Can't reach the CourseMind server. Is the backend running?")
        if res.status_code == 401 and attempt == 0 and _refresh():
            continue
        if res.status_code == 401:
            sign_out()
            raise ApiError("Your session expired, please sign in again.")
        if res.status_code >= 400:
            raise ApiError(_detail(res))
        return res


def get(path, params=None):
    return _send("GET", path, params=params).json()


def post(path, body=None):
    return _send("POST", path, json=body).json()


def delete(path):
    return _send("DELETE", path).json()


def upload(path, name, content, mime, form=None):
    return _send("POST", path, files={"file": (name, content, mime)}, data=form or {}).json()


def page_image(source_id, page, box=None):
    """A PNG of one PDF page with the cited passage highlighted. Kept per browser tab so it loads once."""
    saved = st.session_state.setdefault("page_images", {})
    key = (source_id, page, tuple(box or ()))
    if key not in saved:
        params = {"box": ",".join(str(v) for v in box)} if box else None
        saved[key] = _send("GET", f"/sources/{source_id}/page/{page}", params=params).content
    return saved[key]


def ask_stream(course_id, question, history):
    """The answer arrives in small pieces (Server-Sent Events). Yields (event name, data) pairs."""
    body = {"question": question, "history": history}
    for attempt in range(2):
        try:
            with httpx.stream(
                "POST", f"{API_URL}/api/courses/{course_id}/ask", headers=_headers(), json=body, timeout=TIMEOUT
            ) as res:
                if res.status_code == 401 and attempt == 0 and _refresh():
                    continue
                if res.status_code >= 400:
                    res.read()
                    raise ApiError(_detail(res))
                name = None
                for line in res.iter_lines():
                    if line.startswith("event: "):
                        name = line[len("event: "):]
                    elif line.startswith("data: "):
                        yield name, json.loads(line[len("data: "):])
                return
        except httpx.HTTPError:
            raise ApiError("Can't reach the CourseMind server. Is the backend running?")
