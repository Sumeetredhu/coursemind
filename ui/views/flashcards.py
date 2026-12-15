"""Flashcards with spaced repetition. The backend decides when each card comes back
(see api/app/srs.py): cards you find hard come back sooner, easy ones much later."""

import streamlit as st

import api
import citations

GRADES = {
    "again": "🔁 Again",
    "hard": "😓 Hard",
    "good": "🙂 Good",
    "easy": "😎 Easy",
}


def show(course):
    course_id = course["id"]
    topics = {t["id"]: t["title"] for t in course["topics"]}

    mode_col, topic_col = st.columns(2)
    with mode_col:
        mode = st.segmented_control("Which cards", ["Due now", "All cards"], default="Due now", key="card_mode")
    with topic_col:
        topic = st.selectbox("Topic", [None, *topics], format_func=lambda t: topics.get(t, "All topics"),
                             key=f"card_topic-{course_id}")

    params = {"due": mode != "All cards"}
    if topic:
        params["topic_id"] = topic
    data = api.get(f"/courses/{course_id}/flashcards", params)
    st.caption(f"{data['due']} due now · {data['total']} cards in total")

    cards = data["cards"]
    if not cards:
        if data["total"] == 0:
            st.info("Flashcards are made together with the notes. Go to Notes and click Make notes.")
        else:
            st.success("Nothing is due right now. 🎉 Come back later, or switch to All cards.")
        return

    # Cards come sorted by when they are due, so the first one is the one to study now.
    card = cards[0]
    with st.container(border=True):
        if card["topic"]:
            st.caption(card["topic"])
        st.markdown(f"### {card['front']}")

        if st.session_state.get("revealed") != card["id"]:
            if st.button("Show answer", type="primary"):
                st.session_state.revealed = card["id"]
                st.rerun()
            return

        st.divider()
        st.markdown(card["back"])
        citations.row(citations.pick(card["cites"], data["citations"]), key=f"card-{card['id']}")

    st.write("How well did you know it?")
    with st.container(horizontal=True):
        for grade, label in GRADES.items():
            if st.button(label, key=f"grade-{grade}"):
                result = api.post(f"/flashcards/{card['id']}/review", {"grade": grade})
                st.session_state.revealed = None
                st.toast(f"See you {when(result['interval_days'])}")
                st.rerun()


def when(days):
    if days < 1:
        return "in a few minutes"
    if days < 2:
        return "tomorrow"
    return f"in {round(days)} days"
