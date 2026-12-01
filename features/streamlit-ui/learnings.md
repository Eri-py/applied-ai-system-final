# Learnings

- Run tests with `.venv/Scripts/python.exe -m pytest` — bare `python` is the Windows Store stub. Install packages with `uv pip install --python .venv/Scripts/python.exe <pkg>` (the venv has no pip).
- Baseline: 315 tests passing on main.

- Task 1: `WhyNotOutcome` and public `why_not_outcome` now live in `src/why_not.py`; `src/app.py` imports them. A Streamlit front end can import them directly. Baseline is now 318 tests.

- Task 2: streamlit 1.67.0 installed (requirements: `streamlit>=1.67`). `AppTest.from_file` resolves relative paths against the calling test file, so tests use an absolute `APP` path. Widget order in AppTest: `at.selectbox[0]` is Songs, `[1]` Scoring mode, `at.text_input[0]` is the request; the sidebar Why-not input is `text_input[1]` (verify, or find it by label). Reasons render as `st.markdown("- ...")`, song rows as `**N. Title** — ...`. Stub failures by wrapping `src.agent.check_playlist` (AppTest runs in-process, so monkeypatch works). Suite is now 324 tests.
