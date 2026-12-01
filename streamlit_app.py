"""Streamlit front end for VibeFinder 2.0: `streamlit run streamlit_app.py`."""

from __future__ import annotations

import streamlit as st
from dotenv import load_dotenv

from src.agent import VibeAgent
from src.llm import build_backend
from src.obs import RunLogger, logging_enabled, new_run_id
from src.recommender import SCORING_MODES, load_songs
from src.retrieval import DEFAULT_NOTES_DIR, NoteRetriever, load_notes
from src.why_not import why_not_outcome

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


def render_why_not(outcome) -> None:
    found = outcome.explained
    if found is None and outcome.candidates:
        st.write(f'"{outcome.query}" matches several songs; be more specific:')
        st.markdown("\n".join(f"- {title}" for title in outcome.candidates))
    elif found is None:
        st.write(f'"{outcome.query}" is not in the catalog.')
    elif found.position is not None:
        st.write(f"{found.song['title']} is on the playlist at position {found.position}.")
    else:
        st.write(f"**{found.song['title']}** by {found.song['artist']} ({found.score:.2f})")
        st.markdown("\n".join(f"- {reason}" for reason in found.reasons))
        st.write(f"Not on the playlist: {found.detail}")


def render_details(result, why_not_query: str) -> None:
    if why_not_query:
        outcome = why_not_outcome(why_not_query, result, load_songs())
        with st.expander(f'Why not "{why_not_query}"?', expanded=False):
            render_why_not(outcome)

    with st.expander("Retrieved notes", expanded=False):
        if result.hits:
            st.markdown("\n".join(f"- {h.score:.2f} · {h.title} [{h.id}]" for h in result.hits))
        else:
            st.write("none")

    with st.expander("Derived profile", expanded=False):
        shown = {k: v for k, v in result.profile.items() if not k.startswith("_")}
        st.markdown("\n".join(f"- {key}: {shown[key]}" for key in sorted(shown)))
        if result.rationale:
            st.write(f"why: {result.rationale}")
        for note in result.clamp_notes:
            st.write(f"[clamped] {note}")

    with st.expander("Agent loop", expanded=False):
        for attempt in result.attempts:
            status = "PASS" if attempt["ok"] else "FAIL"
            st.markdown(
                f"**Attempt {attempt['iteration']}**: k={attempt['k']} order={attempt['order']} "
                f"diversify={attempt['diversify']} → {status}"
            )
            for code in attempt.get("failures", []):
                st.markdown(f"- failed: {code}")
            for action in attempt.get("repairs", []) or []:
                st.markdown(f"- repair: {action}")

    report = result.confidence
    if report:
        with st.expander("Confidence breakdown", expanded=False):
            st.markdown("\n".join(f"- {key}: {report.components[key]:.2f}" for key in sorted(report.components)))
            for note in report.notes:
                st.write(f"note: {note}")

    if result.summary:
        with st.expander("Summary", expanded=False):
            st.write(result.summary)


def render_result(result, why_not_query: str = "") -> None:
    if result.refused:
        code = result.guardrail.code if result.guardrail else ""
        suffix = f" (guardrail: {code})" if code else ""
        st.error(f"{result.refusal}{suffix}")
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
    render_details(result, why_not_query)


st.title("VibeFinder")
st.write("Describe what you want to hear. Every song comes with its reasons.")

def start_run() -> None:
    st.session_state["running"] = True


# Streamlit doesn't lock widgets mid-run; the click callback raises this flag before the rerun.
locked = st.session_state.get("running", False)

with st.sidebar:
    st.header("Settings")
    k_choice = st.selectbox("Songs", ["Auto", *range(1, 11)], disabled=locked)
    mode_choice = st.selectbox("Scoring mode", ["Auto", *sorted(SCORING_MODES)], disabled=locked)
    offline = st.toggle("Offline only", disabled=locked)
    why_not_text = st.text_input("Why not…?", placeholder="A song title (optional)", disabled=locked)

request = st.text_input(
    "Your request", placeholder="e.g. something gentle for a rainy sunday morning", disabled=locked
)
st.button(
    "Find songs", type="primary", disabled=locked or not request.strip(), on_click=start_run
)

if locked:
    # Runs in the rerun after the click, so the disabled widgets above are already on screen.
    st.session_state.pop("run_error", None)
    try:
        with st.spinner("Planning, retrieving notes and checking the playlist…"):
            st.session_state["result"] = run_agent(
                request,
                None if k_choice == "Auto" else k_choice,
                None if mode_choice == "Auto" else mode_choice,
                offline,
            )
            # Pinned to the run so the expander matches the result after later sidebar edits.
            st.session_state["why_not_query"] = why_not_text.strip()
    except Exception as error:  # noqa: BLE001 - shown to the user after the unlock rerun
        st.session_state["run_error"] = f"The run failed: {error}"
    finally:
        st.session_state["running"] = False
    st.rerun()

if "run_error" in st.session_state:
    st.error(st.session_state["run_error"])

if "result" in st.session_state:
    render_result(st.session_state["result"], st.session_state.get("why_not_query", ""))
else:
    st.subheader("No playlist yet")
    for example in EXAMPLES:
        st.text(example)
