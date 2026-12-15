"""Past papers: upload old exams, see every question and which topics get asked the most."""

import streamlit as st

import api
from views.sources import BUSY, STATUS


def show(course):
    course_id = course["id"]

    with st.form("add_paper", clear_on_submit=True):
        st.markdown("**Upload a past paper**")
        file_col, year_col = st.columns([3, 1])
        file = file_col.file_uploader("Exam paper (PDF)", type="pdf")
        year = year_col.number_input("Year (optional)", min_value=1990, max_value=2100, value=None, step=1)
        if st.form_submit_button("Upload paper") and file:
            form = {"role": "paper"}
            if year:
                form["year"] = str(int(year))
            try:
                api.upload(f"/courses/{course_id}/pdf", file.name, file.getvalue(), "application/pdf", form)
                st.toast("Uploaded. Pulling out the questions now.")
            except api.ApiError as e:
                st.error(str(e))

    papers = [s for s in course["sources"] if s["role"] == "paper"]
    busy = any(p["status"] in BUSY for p in papers)
    st.fragment(papers_page, run_every=5 if busy else None)(course_id, busy)


def papers_page(course_id, was_busy):
    data = api.get(f"/courses/{course_id}/papers")
    busy = any(p["status"] in BUSY for p in data["papers"])
    if was_busy and not busy:
        st.rerun()

    if not data["papers"]:
        st.info("Upload old exam papers and CourseMind will list every question and show which topics come up most.")
        return

    st.subheader("Your papers")
    for paper in data["papers"]:
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            year = f" ({paper['year']})" if paper["year"] else ""
            st.markdown(f"📝 **{paper['title']}**{year}")
            label, color, icon = STATUS.get(paper["status"], STATUS["queued"])
            st.badge(label, color=color, icon=icon)
            if paper["error"]:
                st.caption(paper["error"])
            if st.button("Delete", key=f"delete-paper-{paper['id']}", type="tertiary"):
                api.delete(f"/sources/{paper['id']}")
                st.rerun()

    questions = data["questions"]
    if not questions:
        return

    topics = [t for t in data["topics"] if t["questions"]]
    if topics:
        st.subheader("What gets asked the most")
        years = max(1, len(data["years"]))
        st.dataframe(
            [
                {"Topic": t["title"], "Years asked": t["years"], "Questions": t["questions"], "Total marks": t["marks"]}
                for t in topics
            ],
            hide_index=True,
            width="stretch",
            column_config={
                "Years asked": st.column_config.ProgressColumn(
                    "Years asked", min_value=0, max_value=years, format=f"%d of {years}"
                ),
            },
        )
    elif not data["topics"]:
        st.info("Make the notes first, then each question gets matched to a topic.")

    st.subheader(f"All questions ({len(questions)})")
    names = {t["id"]: t["title"] for t in data["topics"]}
    picked = st.selectbox("Show questions on", [None, *names], format_func=lambda t: names.get(t, "Every topic"),
                          key=f"paper_topic-{course_id}")
    for q in questions:
        if picked and q["topic_id"] != picked:
            continue
        details = [str(q["year"]) if q["year"] else q["paper"], f"Q{q['number']}" if q["number"] else ""]
        if q["marks"]:
            details.append(f"{q['marks']:g} marks")
        if q["topic_id"] in names:
            details.append(names[q["topic_id"]])
        with st.container(border=True):
            st.caption(" · ".join(d for d in details if d))
            st.markdown(q["text"])
