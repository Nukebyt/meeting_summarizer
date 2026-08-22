"""Streamlit frontend: upload a meeting recording and view its transcript/summary."""

import streamlit as st
import requests

from transcribe import SUPPORTED_EXTENSIONS

BACKEND_URL = "http://localhost:8001"

st.set_page_config(page_title="Meeting Summarizer", layout="wide")

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Inter:wght@400;500;600&display=swap');

:root {
    --accent: #B5472F;
    --ink: #171512;
    --paper: #F9F8F4;
    --surface: #FFFFFF;
    --border: #E2DFD5;
    --muted: #6B6559;
}

html, body, [class*="css"] { font-family: 'Inter', -apple-system, sans-serif; }

h1, h2, h3 { font-family: 'Fraunces', Georgia, serif !important; font-weight: 600 !important; letter-spacing: -0.01em; }

[data-testid="stAppViewContainer"] { background-color: var(--paper); }
[data-testid="stHeader"] { background-color: transparent; }

[data-testid="stSidebar"] {
    background-color: var(--surface);
    border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] h2 {
    font-family: 'Inter', sans-serif !important;
    font-size: 0.72rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted) !important;
    font-weight: 600 !important;
    border-bottom: 1px solid var(--border);
    padding-bottom: 0.5rem;
}

[data-testid="stSidebar"] button {
    background: transparent !important;
    border: none !important;
    border-left: 2px solid transparent !important;
    border-radius: 0 !important;
    text-align: left !important;
    color: var(--ink) !important;
    font-weight: 400 !important;
    box-shadow: none !important;
    transition: background-color 0.15s ease, border-color 0.15s ease;
}
[data-testid="stSidebar"] button:hover {
    background-color: #F1EFE8 !important;
    border-left-color: var(--accent) !important;
}
[data-testid="stSidebar"] button p { font-size: 0.85rem !important; }

[class*="st-key-delete-"] button {
    border-left: none !important;
    text-align: center !important;
    color: var(--muted) !important;
    padding: 0.25rem !important;
    opacity: 0.6;
}
[class*="st-key-delete-"] button:hover {
    background-color: transparent !important;
    color: var(--accent) !important;
    opacity: 1;
}

.stButton button[kind="primary"] {
    background-color: var(--accent) !important;
    border: 1px solid var(--accent) !important;
    border-radius: 3px !important;
    box-shadow: none !important;
    font-weight: 500 !important;
    transition: opacity 0.15s ease;
}
.stButton button[kind="primary"]:hover { opacity: 0.85; }

[data-testid="stFileUploaderDropzone"] {
    border: 1px dashed var(--border) !important;
    border-radius: 4px !important;
    background-color: var(--surface) !important;
    box-shadow: none !important;
}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
    font-size: 1.05rem;
    line-height: 1.65;
}

[data-testid="stTable"] table { border-collapse: collapse; width: 100%; }
[data-testid="stTable"] thead th {
    text-align: left !important;
    font-size: 0.7rem !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted) !important;
    font-weight: 600 !important;
    border-bottom: 1px solid var(--ink) !important;
    background-color: transparent !important;
}
[data-testid="stTable"] tbody td {
    border-bottom: 1px solid var(--border) !important;
    background-color: transparent !important;
    font-size: 1rem !important;
}

.key-decisions { padding-left: 1.2rem; margin: 0; }
.key-decisions li {
    font-size: 1.2rem !important;
    font-weight: 600 !important;
    line-height: 1.5 !important;
    margin-bottom: 0.35rem;
}

[data-testid="stExpander"] {
    border: 1px solid var(--border) !important;
    border-radius: 4px !important;
    box-shadow: none !important;
}

.section-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    font-weight: 600;
    margin-bottom: 0.4rem;
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_meeting(meeting: dict) -> None:
    left, right = st.columns([2, 1], gap="large")

    with left:
        st.markdown('<div class="section-label">Summary</div>', unsafe_allow_html=True)
        st.write(meeting["summary"])

        if meeting["action_items"]:
            st.markdown('<div class="section-label">Action Items</div>', unsafe_allow_html=True)
            st.table(
                [
                    {
                        "Task": item["task"],
                        "Owner": item["owner"] or "—",
                        "Deadline": item["deadline"] or "—",
                    }
                    for item in meeting["action_items"]
                ]
            )

        with st.expander("Full transcript"):
            st.write(meeting["transcript"])

    with right:
        if meeting["key_decisions"]:
            st.markdown('<div class="section-label">Key Decisions</div>', unsafe_allow_html=True)
            items_html = "".join(f"<li>{decision}</li>" for decision in meeting["key_decisions"])
            st.markdown(f'<ul class="key-decisions">{items_html}</ul>', unsafe_allow_html=True)


st.title("Meeting Summarizer")
st.caption("Transcribes and extracts action items from local recordings. Runs entirely on this machine.")

with st.sidebar:
    st.markdown("## Past Meetings")
    try:
        past_meetings = requests.get(f"{BACKEND_URL}/meetings", timeout=10).json()
    except requests.exceptions.ConnectionError:
        past_meetings = []
        st.error("Backend not reachable. Is `uvicorn main:app` running?")

    selected_id = None
    for m in past_meetings:
        label = f"{m['filename']} · {m['status']}"
        nav_col, delete_col = st.columns([5, 1])
        with nav_col:
            if st.button(label, key=f"meeting-{m['id']}", use_container_width=True):
                selected_id = m["id"]
        with delete_col:
            if st.button("🗑", key=f"delete-{m['id']}", help="Delete this meeting"):
                requests.delete(f"{BACKEND_URL}/meetings/{m['id']}", timeout=10)
                st.rerun()

if selected_id is not None:
    detail = requests.get(f"{BACKEND_URL}/meetings/{selected_id}", timeout=10).json()
    st.caption(f"Viewing: {detail['filename']}")
    render_meeting(detail)

else:
    uploaded_file = st.file_uploader(
        "Upload a meeting recording",
        type=[ext.lstrip(".") for ext in SUPPORTED_EXTENSIONS],
    )

    if uploaded_file is not None and st.button("Process", type="primary"):
        with st.spinner("Transcribing and summarizing... this can take a minute or two on CPU."):
            try:
                response = requests.post(
                    f"{BACKEND_URL}/upload",
                    files={"file": (uploaded_file.name, uploaded_file.getvalue())},
                    timeout=600,
                )
            except requests.exceptions.ConnectionError:
                st.error("Backend not reachable. Is `uvicorn main:app` running?")
                st.stop()

        if response.status_code != 200:
            st.error(f"Processing failed: {response.json().get('detail', response.text)}")
        else:
            st.success("Done!")
            render_meeting(response.json())
