"""Ask: chat with your own course material. The answer streams in word by word,
and every [n] in it has a matching tag that opens the source."""

import streamlit as st

import api
import citations

STARTERS = [
    "Explain the main ideas of this course simply",
    "What are the most important definitions?",
    "Give me one tricky exam-style question with its answer",
]


def show(course):
    course_id = course["id"]
    # One chat per course, kept for as long as this browser tab is open.
    messages = st.session_state.setdefault("chats", {}).setdefault(course_id, [])

    top, clear = st.columns([5, 1], vertical_alignment="bottom")
    top.caption("Answers only use your own material. Click a tag to see where a line came from.")
    if messages and clear.button("Clear chat"):
        messages.clear()
        st.rerun()

    question = None
    if not messages:
        with st.container(horizontal=True):
            for i, text in enumerate(STARTERS):
                if st.button(text, key=f"starter-{i}"):
                    question = text

    for i, message in enumerate(messages):
        show_message(message, key=f"chat-{course_id}-{i}")

    typed = st.chat_input("Ask anything about this course")
    question = typed or question
    if question:
        answer(course_id, question, messages)


def show_message(message, key):
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        if message.get("error"):
            st.error(message["error"])
        used = citations.numbered(message["text"], message.get("sources", []))
        if used:
            citations.row([c for _, c in used], key=key, numbers=[n for n, _ in used])


def answer(course_id, question, messages):
    history = [{"role": m["role"], "text": m["text"]} for m in messages if m["text"]]
    messages.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.markdown(question)

    reply = {"role": "assistant", "text": "", "sources": []}
    with st.chat_message("assistant"):

        def pieces():
            for event, data in api.ask_stream(course_id, question, history):
                if event == "sources":
                    reply["sources"] = data
                elif event == "text":
                    yield data["text"]
                elif event == "error":
                    reply["error"] = data["message"]

        try:
            written = st.write_stream(pieces())
            reply["text"] = written if isinstance(written, str) else "".join(map(str, written))
        except api.ApiError as e:
            reply["error"] = str(e)

    messages.append(reply)
    st.rerun()  # draw it again, now with the source tags under the answer
