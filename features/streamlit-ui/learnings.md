# Learnings

- Run tests with `.venv/Scripts/python.exe -m pytest` — bare `python` is the Windows Store stub. Install packages with `uv pip install --python .venv/Scripts/python.exe <pkg>` (the venv has no pip).
- Baseline: 315 tests passing on main.

- Task 1: `WhyNotOutcome` and public `why_not_outcome` now live in `src/why_not.py`; `src/app.py` imports them. A Streamlit front end can import them directly. Baseline is now 318 tests.

- Task 2: streamlit 1.67.0 installed (requirements: `streamlit>=1.67`). `AppTest.from_file` resolves relative paths against the calling test file, so tests use an absolute `APP` path. Widget order in AppTest: `at.selectbox[0]` is Songs, `[1]` Scoring mode, `at.text_input[0]` is the request; the sidebar Why-not input is `text_input[1]` (verify, or find it by label). Reasons render as `st.markdown("- ...")`, song rows as `**N. Title** — ...`. Stub failures by wrapping `src.agent.check_playlist` (AppTest runs in-process, so monkeypatch works). Suite is now 324 tests.

## Task 3
- Widget indexes confirmed: `at.text_input[1]` is Why-not, `at.selectbox[1]` is Scoring mode, `at.toggle[0]` is Offline.
- The why-not query is stored in `st.session_state["why_not_query"]` at click time, next to the result, so editing the sidebar later cannot desync the expander.
- Offline-toggle test: `monkeypatch.setattr("dotenv.load_dotenv", ...)` works because the app calls `load_dotenv()` at import via `from dotenv import load_dotenv` on each AppTest run.
- AppTest: `at.expander[i].markdown` lists the markdown inside an expander; `.label` is the title.
- Heredoc-written Python scripts via the Bash tool turned `\n` into a real newline; use the Edit tool for source containing backslash escapes.

- Streamlit does not lock widgets mid-run: a click during a run queues another. Use an on_click flag, run the agent in the following pass, clear the flag in finally, then st.rerun(). Catch exceptions and rerun too, or the last-rendered disabled widgets stay locked on screen.

- `load_dotenv()` in `streamlit_app.py` runs on every AppTest run and adds any variable not already set, so a local `.env` key leaks into `os.environ` for later test modules. The autouse `offline_env` fixture now patches `dotenv.load_dotenv` to a no-op, and a regression test asserts `ANTHROPIC_API_KEY` stays absent. The earlier claim that a local key never reaches the test suite was wrong.
