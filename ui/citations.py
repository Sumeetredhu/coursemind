"""Source tags. Clicking one opens the exact PDF page (with the passage highlighted)
or plays the lecture video from the exact second.

A citation is a dict the backend sends for one chunk of material:
  {"id", "source_id", "title", "kind" ("pdf" or "youtube"), "page", "bbox",
   "start", "end", "video_id", "label", "snippet"}
"""

import re

import streamlit as st

import api


def clock(seconds):
    total = int(seconds or 0)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def short_label(cite):
    if cite["kind"] == "youtube":
        return f"▶ {clock(cite['start'])}"
    return f"📄 p. {cite['page']}"


def whole_source(source):
    """A citation for a whole source, so the Sources page can open it from the start."""
    video = source["kind"] == "youtube"
    return {
        "id": f"source-{source['id']}",
        "source_id": source["id"],
        "title": source["title"],
        "kind": source["kind"],
        "page": None if video else 1,
        "bbox": None,
        "start": 0 if video else None,
        "video_id": source["video_id"],
        "label": "from the start" if video else "page 1",
        "snippet": "",
    }


def pick(ids, lookup):
    """Turn a list of chunk ids into citations, skipping any the backend didn't send."""
    return [lookup[i] for i in ids if i in lookup]


def numbered(text, sources):
    """Find the [2] or [1, 3] markers in an answer and return [(2, citation), ...] for the ones used."""
    used = []
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text or ""):
        for n in (int(x) for x in group.split(",")):
            if 1 <= n <= len(sources) and n not in used:
                used.append(n)
    return [(n, sources[n - 1]) for n in sorted(used)]


@st.dialog("Source", width="large")
def open_source(cite):
    st.markdown(f"**{cite['title']}** · {cite['label']}")
    if cite["kind"] == "youtube":
        st.video(f"https://www.youtube.com/watch?v={cite['video_id']}", start_time=int(cite["start"] or 0), autoplay=True)
        if cite.get("snippet"):
            st.caption("What was said here")
            st.write(cite["snippet"] + "…")
    else:
        try:
            st.image(api.page_image(cite["source_id"], cite["page"] or 1, cite.get("bbox")), width="stretch")
        except api.ApiError as e:
            st.error(str(e))


def row(cites, key, numbers=None):
    """A row of small clickable tags. `key` must be unique on the page."""
    if not cites:
        return
    with st.container(horizontal=True, gap="small"):
        for i, cite in enumerate(cites):
            label = short_label(cite)
            if numbers:
                label = f"[{numbers[i]}] {label}"
            if st.button(label, key=f"{key}-{i}", type="tertiary", help=f"{cite['title']}, {cite['label']}"):
                open_source(cite)
