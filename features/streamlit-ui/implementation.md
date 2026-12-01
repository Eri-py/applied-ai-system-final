# Streamlit UI — Implementation Plan

## Summary

This plan adds a single-page local Streamlit app, `streamlit_app.py`, that runs the existing
`VibeAgent` on a typed request with the CLI's settings: song count, mode, offline and why-not.
The app shows the playlist and its reasons up front. The notes, profile, agent loop, confidence,
summary and why-not sections are collapsed. Refusal, model fallback and unresolved constraints
get visible banners. It follows `ui-mocks/vibefinder-ui-mockup.html`.

## Approach & Key Decisions

- **The entry point is a new `streamlit_app.py` at the repo root, started with
  `streamlit run streamlit_app.py`.** `streamlit run` puts the script's own folder on
  `sys.path`, so a file inside `src/` could not `import src.…`. At the root, the existing imports
  work unchanged. All UI code lives in this one file. `src/app.py` remains the CLI: its job is to
  parse arguments and render text (`.claude/rules/core.md` § Code organization), so the
  Streamlit page gets its own file instead of being folded into it.
- **The UI calls the agent the same way the CLI's `main()` does.** It builds `load_songs()`,
  `NoteRetriever(load_notes(DEFAULT_NOTES_DIR))`, `build_backend(force_offline=…)` and
  `VibeAgent(...)`, then calls `.run(request, overrides={"k": …, "mode": …})`. The UI never
  re-scores, re-ranks or re-renders anything the agent already produced. It only lays out the
  fields of `PlaylistResult`. A parity test against the CLI's `--json` output enforces "the same
  playlist as the CLI".
- **The why-not glue moves into `src/why_not.py` (Task 1).** Today the `WhyNotOutcome` dataclass
  and the find-then-explain step live in `src/app.py` (`_why_not_outcome`), which the UI cannot
  reuse without importing a private CLI helper. Moving them into `src/why_not.py` as a public
  `why_not_outcome(query, result, songs)` gives both front ends one source. This is the change
  the earlier review declined as N2. It is taken now because a second caller exists. The CLI's
  text output does not change.
- **The app uses Streamlit's built-in widgets, with no custom components or JS.**
  - The sidebar holds the settings: a `selectbox` for the song count (`Auto`, 1–10), a
    `selectbox` for the mode (`Auto` plus `sorted(SCORING_MODES)`), a `toggle` for offline,
    and a `text_input` for why-not.
  - The main column holds a `text_input` for the request and a primary `button` that is
    disabled while the request is empty.
  - The run happens inside `st.spinner`, and the collapsed sections are `st.expander`.
  - `st.error`, `st.info` and `st.warning` give the refused, fallback and unresolved banners.
  - The mockup's stepper becomes a selectbox, because a selectbox can show `Auto`. The spec says
    pixel parity is not required.
  - A `.streamlit/config.toml` sets the light theme's primary color to the mockup's system blue
    (`#007AFF`). There are no CSS overrides.
- **`.env` is loaded at the top of `streamlit_app.py`,** as the CLI does in its `__main__`
  block. Tests always set `VIBEFINDER_OFFLINE=1` and `VIBEFINDER_NO_LOG=1` through
  monkeypatch, and `load_dotenv()` never overrides variables already set, so a local key never
  reaches the test suite.
- **Tests use Streamlit's headless `streamlit.testing.v1.AppTest`,** which runs the script and
  exposes its widgets and elements, so no browser is needed.

## Out of Scope

- From the spec: the `--tool-loop` path, the `--no-retrieval` ablation and `--json` output;
  deployment and hosting; accounts, saved playlists and run history; audio, album art and
  streaming links; editing the catalog or notes; any change to scoring, ranking, checks, repairs,
  the CLI's output or the run-log format; mobile-specific layouts.
- Deferred by this plan:
  - custom CSS or components to match the mockup pixel for pixel
  - a UI verbose or trace mode
  - the CLI's `[clamped]` notes and per-field `<- source` annotations beyond what the profile
    expander shows

## Dependencies and Configuration

- `requirements.txt`: add `streamlit`, with a lower bound at the version installed in this task.
  It must be 1.28 or later, which `AppTest` requires.
- `.streamlit/config.toml` (new): theme primary color only.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `src/why_not.py` | edit | Add `WhyNotOutcome` and `why_not_outcome()` | One source for the CLI and the UI |
| `src/app.py` | edit | Import the moved outcome and delete the local copies | Avoid duplication; output unchanged |
| `tests/test_why_not.py` | edit | Tests for `why_not_outcome()` | Mirrors `src/why_not.py` |
| `streamlit_app.py` | add | The Streamlit page | Entry point at the root so `src` imports resolve |
| `.streamlit/config.toml` | add | Theme primary color | Bring the mockup's tint into Streamlit |
| `requirements.txt` | edit | Add `streamlit` | New dependency |
| `README.md` | edit | Document `streamlit run streamlit_app.py` | Spec: "documented start command" |
| `tests/test_streamlit_app.py` | add | `AppTest` tests for the page | Covers the spec's acceptance criteria |

## Tasks

### Task 1 — Move the why-not outcome into `src/why_not.py`

- **Objective:** Make the find-then-explain step reusable by a second front end, without
  changing the CLI's output.
- **Files:** `src/why_not.py`, `src/app.py`, `tests/test_why_not.py`
- **Details:**
  - Move the `WhyNotOutcome` dataclass (`query`, `explained: Optional[WhyNot]`,
    `candidates: List[str]`) from `src/app.py` into `src/why_not.py`.
  - Rename `_why_not_outcome` to a public
    `why_not_outcome(query: str, result: PlaylistResult, songs: List[Dict]) -> WhyNotOutcome`
    in `src/why_not.py`, with the same body: `find_song`, then `explain` when one song matches.
  - Make `src/app.py` import both names and remove its own copies. `_render_why_not` and
    `render` stay in `app.py`, unchanged.
- **Success criteria:**
  - New tests in `tests/test_why_not.py` show that `why_not_outcome` returns an explained
    outcome for a unique title, sorted candidates for `"night"`, and an empty outcome (no
    explanation, no candidates) for an unknown title. These use a hand-built `PlaylistResult`
    as the existing tests do.
  - All existing `tests/test_system.py` why-not tests pass unchanged.
  - `pytest` passes.

### Task 2 — Streamlit page: settings, run and the always-visible results

- **Objective:** Ship a runnable page that takes a request and settings, runs the agent, and
  shows everything the spec says must be visible without a click.
- **Files:** `streamlit_app.py`, `.streamlit/config.toml`, `requirements.txt`, `README.md`,
  `tests/test_streamlit_app.py`
- **Details:**
  - Load the `developing-with-streamlit` skill first.
  - Install `streamlit` into `.venv` with
    `uv pip install --python .venv/Scripts/python.exe streamlit`, then add it to
    `requirements.txt` with a lower bound at the installed version.
  - `streamlit_app.py`:
    - Start with `load_dotenv()`, `st.set_page_config(page_title="VibeFinder", layout="wide")`,
      then the title "VibeFinder" and the tagline "Describe what you want to hear. Every song
      comes with its reasons."
    - **Sidebar ("Settings"):** Songs `selectbox` (`"Auto"`, 1–10); Scoring mode `selectbox`
      (`"Auto"` plus `sorted(SCORING_MODES)` from `src.recommender`); an "Offline only"
      `toggle`; a "Why not…?" `text_input` (optional). `"Auto"` maps to `None` in the
      overrides, as an unset CLI flag does.
    - **Main column:**
      - a request `text_input` with placeholder
        `e.g. something gentle for a rainy sunday morning`
      - a primary "Find songs" button with `disabled=not request.strip()`
      - before any run, an empty state: "No playlist yet" and the three example requests from
        the mockup, as plain text
    - **On click,** inside `st.spinner("Planning, retrieving notes and checking the playlist…")`:
      - build the agent exactly as `src/app.py` `main()` does, with
        `RunLogger(run_id=new_run_id(), enabled=logging_enabled())` and
        `build_backend(logger=…, force_offline=offline)`
      - run `result = agent.run(request, overrides={"k": k, "mode": mode})`
      - keep `result` in `st.session_state`, so that a later rerun (for example, toggling an
        expander) still shows it
      - a click is the only thing that starts a run, and Streamlit blocks the script while it
        runs, which satisfies "cannot start another run"
    - **Render, in order:**
      - If `result.refused`: `st.error` with `result.refusal` and the guardrail code
        (`result.guardrail.code`), and nothing else.
      - Otherwise:
        - a caption `Planner: {result.backend_detail} · {M} min {S} sec of music`
        - if `result.degraded`: `st.info` with "The model call failed, so the offline planner
          was used." plus `result.degrade_reason`
        - if `result.verdict.failures`: `st.warning` with "This playlist doesn't fully meet
          your request." and one bullet per failure, `[{code}] {detail}`
        - a "Playlist" header with the confidence `{value:.2f} · {band.title()}`
        - per song in `result.picks`: a numbered row showing the title, artist, genre, length
          (`m:ss`), score (2 dp) and per-song confidence (`result.confidence.per_song[id]`,
          2 dp), followed by that song's reasons. Reasons come from splitting the pick's
          reasons string on `;`, as `render()` in `src/app.py` does, and print in the
          existing `reason (+N.NN)` form.
  - `.streamlit/config.toml`: `[theme]` with `primaryColor = "#007AFF"`.
  - `README.md`: in the setup section, add `streamlit run streamlit_app.py` with one line
    explaining it opens the UI.
  - Do not add the collapsed sections in this task; Task 3 adds them.
- **Success criteria:**
  - `tests/test_streamlit_app.py` uses `AppTest.from_file("streamlit_app.py")`. Every test
    sets `VIBEFINDER_OFFLINE=1` and `VIBEFINDER_NO_LOG=1` with monkeypatch. The tests cover:
    - on first load, the "Find songs" button is disabled and "No playlist yet" is shown
    - after entering "something gentle for a rainy sunday morning" and clicking, the page shows
      the planner caption and the playlist. Its song titles, in order, and their scores equal
      those from `main([request, "--json"])` in `src.app`.
    - a song's reasons appear in `(+N.NN)` form
    - setting Songs to 3 gives a playlist of 3
    - "how do I fix my carburettor" shows the refusal text and `off_domain`, and no playlist
    - a stubbed result with a failure in `verdict.failures` shows the warning (monkeypatch the
      agent's `run`, or `src.agent.check_playlist`, as `tests/test_agent.py` does)
  - `streamlit run streamlit_app.py` starts without errors. Check with a short headless start,
    then stop it.
  - `pytest` passes.

### Task 3 — Collapsed sections, including why-not

- **Objective:** Add the expandable detail sections under the playlist.
- **Files:** `streamlit_app.py`, `tests/test_streamlit_app.py`
- **Details:**
  - After the playlist and only for non-refused runs, add `st.expander` sections with
    `expanded=False`, in this order:
    1. **"Why not "{query}"?"** — only when the why-not field is non-empty. Build it with
       `why_not_outcome(query, result, songs)` from `src.why_not` (Task 1). Show the same
       four outcomes as the CLI's `_render_why_not` in `src/app.py`: ambiguous candidates,
       not in the catalog, on the playlist at position N, or title, artist, score, reasons and
       "Not on the playlist: {detail}".
    2. **"Retrieved notes"** — `result.hits`: score, title and id, or "none".
    3. **"Derived profile"** — the non-underscore `result.profile` keys, sorted, then
       `result.rationale` as "why: …" and each `result.clamp_notes` entry.
    4. **"Agent loop"** — per `result.attempts`: iteration, k, order, diversify, PASS/FAIL,
       failure codes and repairs, as the CLI's AGENT LOOP section shows them.
    5. **"Confidence breakdown"** — the sorted `result.confidence.components` and
       `result.confidence.notes`.
    6. **"Summary"** — `result.summary`.
  - Do not change the always-visible content from Task 2.
- **Success criteria:**
  - `AppTest` tests, run offline:
    - after a run with no why-not text, the expanders "Retrieved notes", "Derived profile",
      "Agent loop", "Confidence breakdown" and "Summary" exist, and no why-not expander exists
    - with why-not `"gym"`, a why-not expander exists and contains "Not on the playlist"
    - with why-not `"night"`, it lists Midnight Coding and Night Drive Loop
    - with an unknown title, it says the song is not in the catalog
    - setting the mode to `energy_focused` shows `energy_focused` in the "Derived profile"
      expander
    - with the offline toggle on and `VIBEFINDER_OFFLINE` unset (`ANTHROPIC_API_KEY` also
      deleted, so no network call is made), the planner caption reads
      `offline (deterministic planner; forced)`
  - `pytest` passes.

### Task 4 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `pytest tests/test_why_not.py tests/test_system.py tests/test_streamlit_app.py` passes.
  - The full `pytest` suite passes with no skips.
