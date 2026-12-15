"""Sources: add YouTube lectures and PDFs, watch them get processed, delete them."""

import streamlit as st

import api
import citations

BUSY = ("queued", "processing")
STATUS = {
    "queued": ("Waiting", "gray", ":material/schedule:"),
    "processing": ("Reading…", "blue", ":material/autorenew:"),
    "ready": ("Ready", "green", ":material/check:"),
    "failed": ("Failed", "red", ":material/error:"),
}


def show(course):
    course_id = course["id"]
    video_col, pdf_col = st.columns(2)

    with video_col, st.form("add_video", clear_on_submit=True):
        st.markdown("**Add a YouTube lecture**")
        link = st.text_input("YouTube link", placeholder="https://www.youtube.com/watch?v=…")
        if st.form_submit_button("Add video") and link.strip():
            try:
                api.post(f"/courses/{course_id}/youtube", {"url": link})
                st.toast("Video added. It's being read now.")
            except api.ApiError as e:
                st.error(str(e))

    with pdf_col, st.form("add_pdf", clear_on_submit=True):
        st.markdown("**Upload PDFs**")
        files = st.file_uploader(
            "Slides, notes or even scanned handwritten pages", type="pdf", accept_multiple_files=True
        )
        if st.form_submit_button("Upload") and files:
            for file in files:
                try:
                    api.upload(f"/courses/{course_id}/pdf", file.name, file.getvalue(), "application/pdf",
                               {"role": "material"})
                except api.ApiError as e:
                    st.error(f"{file.name}: {e}")
            st.toast("Uploaded. Reading them now.")

    busy = any(s["status"] in BUSY for s in course["sources"])
    # A fragment is a part of the page that can rerun on its own. While something is
    # being processed, the list below refreshes itself every 5 seconds.
    st.fragment(source_list, run_every=5 if busy else None)(course_id, busy)

    with st.expander("Delete this course"):
        sure = st.checkbox(f"Yes, delete “{course['name']}” and everything in it")
        if st.button("Delete course", type="primary", disabled=not sure):
            api.delete(f"/courses/{course_id}")
            st.session_state.pop("course_id", None)
            st.rerun()


def source_list(course_id, was_busy):
    course = api.get(f"/courses/{course_id}")
    material = [s for s in course["sources"] if s["role"] == "material"]
    busy = any(s["status"] in BUSY for s in course["sources"])
    if was_busy and not busy:
        st.rerun()  # everything finished: redraw the whole page once and stop refreshing

    st.subheader(f"Your material ({len(material)})")
    if not material:
        st.info("Nothing here yet. Add a lecture video or some slides above.")
        return

    for source in material:
        with st.container(border=True):
            info, status, actions = st.columns([6, 1.3, 2], vertical_alignment="center")
            icon = "▶️" if source["kind"] == "youtube" else "📄"
            info.markdown(f"{icon} **{source['title']}**  \n{describe(source)}")
            if source["error"]:
                info.caption(source["error"])

            label, color, badge_icon = STATUS.get(source["status"], STATUS["queued"])
            with status:
                st.badge(label, color=color, icon=badge_icon)

            with actions, st.container(horizontal=True, gap="small"):
                if st.button("Open", key=f"open-{source['id']}", type="tertiary"):
                    citations.open_source(citations.whole_source(source))
                if source["status"] == "failed" and st.button("Retry", key=f"retry-{source['id']}", type="tertiary"):
                    api.post(f"/sources/{source['id']}/retry")
                    st.rerun()
                if st.button("Delete", key=f"delete-{source['id']}", type="tertiary"):
                    api.delete(f"/sources/{source['id']}")
                    st.rerun()


def describe(source):
    if source["kind"] == "youtube":
        return f"Video · {citations.clock(source['duration_sec'])}" if source["duration_sec"] else "Video"
    pages = source["page_count"]
    return f"PDF · {pages} page{'s' if pages != 1 else ''}" if pages else "PDF"
