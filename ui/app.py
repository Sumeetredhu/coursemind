"""CourseMind frontend. Run it with:  streamlit run app.py

Streamlit runs this whole file from top to bottom every time the user clicks or types
something. Anything that must survive between those runs lives in st.session_state.
"""

import streamlit as st

import api
from views import ask, flashcards, notes, papers, quiz, sources, viva

st.set_page_config(page_title="CourseMind", page_icon="📚", layout="wide")

SECTIONS = {
    "Sources": sources.show,
    "Notes": notes.show,
    "Ask": ask.show,
    "Flashcards": flashcards.show,
    "Past papers": papers.show,
    "Quiz": quiz.show,
    "Viva": viva.show,
}


def login_page():
    _, middle, _ = st.columns([1, 1.4, 1])
    with middle:
        st.title("📚 CourseMind")
        st.write(
            "Put your slides, lecture videos and past papers in one place and turn them into "
            "notes, flashcards, quizzes and a practice viva. Every point links back to where it came from."
        )
        sign_in_tab, sign_up_tab = st.tabs(["Sign in", "Create account"])
        with sign_in_tab, st.form("sign_in"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary", width="stretch"):
                try:
                    api.sign_in(email, password)
                    st.rerun()
                except api.ApiError as e:
                    st.error(str(e))
        with sign_up_tab, st.form("sign_up"):
            email = st.text_input("Email", key="new_email")
            password = st.text_input("Password (at least 6 characters)", type="password", key="new_password")
            if st.form_submit_button("Create account", type="primary", width="stretch"):
                try:
                    api.sign_up(email, password)
                    st.rerun()
                except api.ApiError as e:
                    st.error(str(e))


def sidebar():
    """Shows the course list and returns the id of the chosen course (or None)."""
    # A widget's value can't be changed after it is drawn, so a new course is
    # picked here, before the list is drawn.
    if "open_course" in st.session_state:
        st.session_state.course_id = st.session_state.pop("open_course")

    with st.sidebar:
        st.markdown("## 📚 CourseMind")
        courses = api.get("/courses")
        names = {c["id"]: c["name"] for c in courses}
        if st.session_state.get("course_id") not in names:
            st.session_state.pop("course_id", None)

        chosen = None
        if courses:
            chosen = st.radio("Your courses", list(names), format_func=names.get, key="course_id")

        with st.form("new_course", clear_on_submit=True, border=False):
            name = st.text_input("New course", placeholder="e.g. Operating Systems")
            if st.form_submit_button("➕ Add course") and name.strip():
                course = api.post("/courses", {"name": name})
                st.session_state.open_course = course["id"]
                st.rerun()

        st.divider()
        st.caption(f"Signed in as {st.session_state.email}")
        if st.button("Sign out"):
            api.sign_out()
            st.rerun()
    return chosen


def main():
    if not api.signed_in():
        login_page()
        return

    try:
        course_id = sidebar()
        if not course_id:
            st.title("Welcome to CourseMind 👋")
            st.info("Add your first course in the sidebar, for example the subject you have an exam in next.")
            return

        course = api.get(f"/courses/{course_id}")
        st.title(course["name"])
        section = st.segmented_control(
            "Section", list(SECTIONS), default="Sources", key="section", label_visibility="collapsed"
        )
        SECTIONS[section or "Sources"](course)
    except api.ApiError as e:
        st.error(str(e))
        if not api.signed_in():
            st.button("Go to sign in")


main()
