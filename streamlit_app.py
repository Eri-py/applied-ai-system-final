"""Streamlit front end for VibeFinder 2.0: `streamlit run streamlit_app.py`."""

from __future__ import annotations

import streamlit as st
from dotenv import load_dotenv

from src.agent import VibeAgent
from src.llm import build_backend
from src.obs import RunLogger, logging_enabled, new_run_id
from src.recommender import SCORING_MODES, load_songs
from src.retrieval import DEFAULT_NOTES_DIR, NoteRetriever, load_notes

EXAMPLES = ["music for the gym", "half an hour of lo-fi to wind down", "something for a long drive"]

load_dotenv()
st.set_page_config(page_title="VibeFinder", layout="wide")


def run_agent(request: str, k, mode, offline: bool):
    """Builds the agent as src.app.main() does and runs one request."""
    logger = RunLogger(run_id=new_run_id(), enabled=logging_enabled())
    songs = load_songs()
    retriever = NoteRetriever(load_notes(DEFAULT_NOTES_DIR))
    backend, detail = build_backend(logger=logger, force_offline=offline)
    agent = VibeAgent(
        songs=songs, retriever=retriever, backend=backend, backend_detail=detail, logger=logger
    )
    return agent.run(request, overrides={"k": k, "mode": mode})


def render_result(result) -> None:
    if result.refused:
        code = result.guardrail.code if result.guardrail else ""
        st.error(f"{result.refusal} (guardrail: {code})")
        return

    total = sum(int(song["duration_sec"]) for song, _, _ in result.picks)
    st.caption(f"Planner: {result.backend_detail} · {total // 60} min {total % 60} sec of music")
    if result.degraded:
        st.info(f"The model call failed, so the offline planner was used. {result.degrade_reason}")
    if result.verdict.failures:
        bullets = "\n".join(f"- [{f.code}] {f.detail}" for f in result.verdict.failures)
        st.warning(f"This playlist doesn't fully meet your request.\n\n{bullets}")

    report = result.confidence
    header = "Playlist"
    if report:
        header += f" — confidence {report.value:.2f} · {report.band.title()}"
    st.subheader(header)
    per_song = (report.per_song if report else {}) or {}
    for index, (song, score, reasons) in enumerate(result.picks, start=1):
        secs = int(song["duration_sec"])
        conf = per_song.get(int(song["id"]), 0.0)
        st.markdown(
            f"**{index}. {song['title']}** — {song['artist']} · {song['genre']} · "
            f"{secs // 60}:{secs % 60:02d} · score {score:.2f} · confidence {conf:.2f}"
        )
        for reason in reasons.split(";"):
            if reason.strip():
                st.markdown(f"- {reason.strip()}")


st.title("VibeFinder")
st.write("Describe what you want to hear. Every song comes with its reasons.")

with st.sidebar:
    st.header("Settings")
    k_choice = st.selectbox("Songs", ["Auto", *range(1, 11)])
    mode_choice = st.selectbox("Scoring mode", ["Auto", *sorted(SCORING_MODES)])
    offline = st.toggle("Offline only")
    st.text_input("Why not…?", placeholder="A song title (optional)")

request = st.text_input("Your request", placeholder="e.g. something gentle for a rainy sunday morning")
clicked = st.button("Find songs", type="primary", disabled=not request.strip())

if clicked:
    with st.spinner("Planning, retrieving notes and checking the playlist…"):
        st.session_state["result"] = run_agent(
            request,
            None if k_choice == "Auto" else k_choice,
            None if mode_choice == "Auto" else mode_choice,
            offline,
        )

if "result" in st.session_state:
    render_result(st.session_state["result"])
else:
    st.subheader("No playlist yet")
    for example in EXAMPLES:
        st.text(example)
