"""Viva: a 5 question oral exam on one topic. The examiner goes deeper when you answer
well and easier when you struggle. You can type your answer or say it out loud."""

import streamlit as st

import api
import citations

EXAMINER = "🎓"


def show(course):
    course_id = course["id"]
    vivas = st.session_state.setdefault("vivas", {})
    viva = vivas.get(course_id)

    if not viva:
        start(course)
        return

    st.subheader(f"Viva: {viva['topic']}")
    answered = sum(1 for t in viva["turns"] if "answer" in t)
    st.progress(answered / viva["total"], text=f"{answered} of {viva['total']} questions answered")

    for i, turn in enumerate(viva["turns"]):
        show_turn(i, turn, viva)

    if viva["report"]:
        show_report(viva)
        if st.button("Start another viva", type="primary"):
            vivas.pop(course_id)
            st.rerun()
        return

    reply_box(course_id, viva)
    if st.button("Stop this viva"):
        vivas.pop(course_id)
        st.rerun()


def start(course):
    topics = {t["id"]: t["title"] for t in course["topics"]}
    if not topics:
        st.info("A viva is on one topic. Make the notes first so the course gets split into topics.")
        return
    st.write("Pick a topic. The examiner asks 5 questions, one at a time, and gives feedback after each answer.")
    topic = st.selectbox("Topic", list(topics), format_func=topics.get)
    if st.button("Start viva", type="primary"):
        with st.spinner("The examiner is getting ready…"):
            st.session_state.vivas[course["id"]] = api.post(f"/courses/{course['id']}/viva", {"topic_id": topic})
        st.rerun()


def show_turn(i, turn, viva):
    with st.chat_message("assistant", avatar=EXAMINER):
        st.markdown(f"**Question {i + 1}.** {turn['question']}")
    if "answer" in turn:
        with st.chat_message("user"):
            st.markdown(turn["answer"])
    if "feedback" in turn:
        with st.chat_message("assistant", avatar=EXAMINER):
            st.markdown(turn["feedback"])
            st.caption(f"Score: {turn['score']} / 5")
            used = citations.numbered(turn["feedback"], viva["sources"])
            citations.row([c for _, c in used], key=f"viva-{viva['id']}-{i}", numbers=[n for n, _ in used])


def reply_box(course_id, viva):
    number = len(viva["turns"])
    answer_key = f"viva-answer-{viva['id']}-{number}"

    # A recording is sent to the backend once, and what was said goes into the answer box
    # so you can fix it before sending.
    voice = st.audio_input("🎙️ Say your answer", key=f"viva-voice-{viva['id']}-{number}")
    if voice is not None and st.session_state.get("heard") != voice.file_id:
        with st.spinner("Writing down what you said…"):
            heard = api.upload(f"/viva/{viva['id']}/voice", "answer.wav", voice.getvalue(), "audio/wav")
        st.session_state.heard = voice.file_id
        st.session_state[answer_key] = heard["text"]

    with st.form(f"viva-reply-{viva['id']}-{number}", border=False):
        answer = st.text_area("Or type it", key=answer_key, height=140)
        sent = st.form_submit_button("Send answer", type="primary")
    if sent and not answer.strip():
        st.warning("Write or say an answer first.")
    elif sent:
        with st.spinner("The examiner is thinking…"):
            st.session_state.vivas[course_id] = api.post(f"/viva/{viva['id']}/answer", {"answer": answer})
        st.rerun()


def show_report(viva):
    report = viva["report"]
    lookup = {c["id"]: c for c in viva["sources"]}
    with st.container(border=True):
        st.subheader("Your report")
        st.metric("Viva score", f"{report['score']}%")
        st.markdown(report["summary"])
        if report["strengths"]:
            st.markdown("**What you know well**")
            for strength in report["strengths"]:
                st.markdown(f"- {strength}")
        if report["revise"]:
            st.markdown("**Go back over**")
            for i, item in enumerate(report["revise"]):
                st.markdown(f"- {item['text']}")
                citations.row(citations.pick(item["cites"], lookup), key=f"revise-{viva['id']}-{i}")
