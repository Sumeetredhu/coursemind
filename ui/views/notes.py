"""Notes: topic by topic, with a source tag after every point."""

import streamlit as st

import api
import citations

BUILDING = ("queued", "building")


def show(course):
    busy = course["notes_status"] in BUILDING
    # While notes are being written, this part refreshes every 5 seconds to show progress.
    st.fragment(notes_page, run_every=5 if busy else None)(course["id"], busy)


def notes_page(course_id, was_busy):
    data = api.get(f"/courses/{course_id}/notes")
    status, topics = data["status"], data["topics"]
    busy = status in BUILDING
    if was_busy and not busy:
        st.rerun()

    if busy:
        done = sum(1 for t in topics if t["notes"])
        if topics:
            st.progress(done / len(topics), text=f"Writing notes: {done} of {len(topics)} topics done")
        else:
            st.progress(0.0, text="Reading all your material and splitting it into topics…")
        if data["error"]:
            st.warning(data["error"])
    elif status == "failed":
        st.error(f"Making notes stopped: {data['error']}")
        if st.button("Try again", type="primary"):
            make_notes(course_id)
    elif not topics:
        st.info("Once your sources are ready, CourseMind splits the course into topics and writes notes for each one.")
        if st.button("✨ Make notes", type="primary"):
            make_notes(course_id)
        return

    if not topics:
        return

    names = {t["id"]: f"{i}. {t['title']}" for i, t in enumerate(topics, 1)}
    menu, page = st.columns([1, 3], gap="large")
    with menu:
        chosen = st.radio("Topics", list(names), format_func=names.get, key=f"topic-{course_id}")
        if not busy:
            st.divider()
            if st.button("Remake notes", help="Throws these notes away and writes new ones from all your sources"):
                make_notes(course_id)
    with page:
        topic = next(t for t in topics if t["id"] == chosen)
        show_topic(topic, data["citations"])


def make_notes(course_id):
    api.post(f"/courses/{course_id}/notes")
    st.rerun()


def show_topic(topic, lookup):
    st.header(topic["title"])
    st.caption(topic["summary"])
    notes = topic["notes"]
    if not notes:
        st.info("Notes for this topic are still being written.")
        return

    st.markdown(notes["overview"])
    for s, section in enumerate(notes["sections"]):
        st.subheader(section["heading"])
        for p, point in enumerate(section["points"]):
            st.markdown(f"- {point['text']}")
            citations.row(citations.pick(point["cites"], lookup), key=f"note-{topic['id']}-{s}-{p}")

    if notes["terms"]:
        st.subheader("Key terms")
        for t, term in enumerate(notes["terms"]):
            st.markdown(f"**{term['term']}**: {term['meaning']}")
            citations.row(citations.pick(term["cites"], lookup), key=f"term-{topic['id']}-{t}")
