"""Quiz: fresh questions in the style of your past papers. Multiple choice is checked
right away; short answers are marked by Gemini with feedback."""

import streamlit as st

import api
import citations


def show(course):
    course_id = course["id"]
    # The current quiz for each course: {"quiz": {...}, "results": {...} or None}
    current = st.session_state.setdefault("quizzes", {}).get(course_id)

    if not current:
        new_quiz(course)
    elif current["results"]:
        show_results(course_id, current["quiz"], current["results"])
    else:
        take_quiz(course_id, current["quiz"])


def new_quiz(course):
    topics = {t["id"]: t["title"] for t in course["topics"]}
    with st.form("new_quiz"):
        st.markdown("**Make a quiz**")
        topic = st.selectbox("Topic", [None, *topics], format_func=lambda t: topics.get(t, "The whole course"))
        count = st.slider("Number of questions", min_value=3, max_value=15, value=8)
        if st.form_submit_button("Make quiz", type="primary"):
            with st.spinner("Writing your questions…"):
                quiz = api.post(f"/courses/{course['id']}/quizzes", {"topic_id": topic, "count": count})
            st.session_state.quizzes[course["id"]] = {"quiz": quiz, "results": None}
            st.rerun()
    if course["sources"] and not topics:
        st.caption("Tip: make the notes first to quiz yourself on one topic at a time.")


def take_quiz(course_id, quiz):
    with st.form(f"quiz-{quiz['id']}"):
        for i, q in enumerate(quiz["questions"]):
            st.markdown(f"**{i + 1}. {q['question']}**")
            key = f"answer-{quiz['id']}-{i}"
            if q["kind"] == "mcq":
                st.radio("Your answer", q["options"], index=None, key=key, label_visibility="collapsed")
            else:
                st.text_area("Your answer", key=key, label_visibility="collapsed", placeholder="Write a short answer")
            st.write("")
        submitted = st.form_submit_button("Submit answers", type="primary")

    if submitted:
        answers = [st.session_state.get(f"answer-{quiz['id']}-{i}") or "" for i in range(len(quiz["questions"]))]
        with st.spinner("Marking your answers…"):
            results = api.post(f"/quizzes/{quiz['id']}/submit", {"answers": answers})
        st.session_state.quizzes[course_id]["results"] = results
        st.rerun()

    if st.button("Throw this quiz away"):
        st.session_state.quizzes.pop(course_id)
        st.rerun()


def show_results(course_id, quiz, results):
    st.metric("Your score", f"{results['score']:g}%")
    for i, (q, r) in enumerate(zip(quiz["questions"], results["results"])):
        mark = "✅" if r["score"] >= 1 else "🟡" if r["score"] > 0 else "❌"
        with st.container(border=True):
            st.markdown(f"{mark} **{i + 1}. {q['question']}**")
            st.markdown(f"**Your answer:** {r['given'] or '—'}")
            if r["score"] < 1:
                st.markdown(f"**Model answer:** {r['answer']}")
            st.caption(r["feedback"])
            if r["explanation"]:
                st.markdown(r["explanation"])
            citations.row(citations.pick(r["cites"], results["citations"]), key=f"quiz-{quiz['id']}-{i}")

    if st.button("Make another quiz", type="primary"):
        st.session_state.quizzes.pop(course_id)
        st.rerun()
