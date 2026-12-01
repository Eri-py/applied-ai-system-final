# Learnings

- Run tests with `.venv/Scripts/python.exe -m pytest` — bare `python` is the Windows Store stub. Install packages with `uv pip install --python .venv/Scripts/python.exe <pkg>` (the venv has no pip).
- Baseline: 315 tests passing on main.

- Task 1: `WhyNotOutcome` and public `why_not_outcome` now live in `src/why_not.py`; `src/app.py` imports them. A Streamlit front end can import them directly. Baseline is now 318 tests.
