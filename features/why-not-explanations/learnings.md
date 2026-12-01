# Learnings

- Run tests with `.venv/Scripts/python.exe -m pytest` — bare `python` resolves to the Windows Store stub on this machine.

- Task 1: No stock offline request triggers a critic exclusion (probed 9 requests), so tests
  stub `src.agent.check_playlist` via monkeypatch to return one `energy_outlier` Failure.
  `PlaylistResult.exclusions` is `{song_id: code}`, filtered to ids still in `state.excluded`.

- Task 2: `explain` never mutates the result; `WhyNot` is a plain dataclass so two calls compare equal.
  Real catalog fixtures that work for the lofi/chill/0.4 profile at k=3: undiversified top-3 is
  Midnight Coding, Library Rain, Focus Flow (two LoRoom songs), so Focus Flow gives the `artist`
  diversity rule and Midnight Coding with no LoRoom pick gives the `genre` rule. Iron Lungs is a
  clean `lower_score` / `energy_window` song. `detail` ends with a period; app.py should print it after
  "not on the playlist: " without adding one. `critic_repair` detail names the exclusion code, or the
  earlier attempt number plus its `repairs` list.

- Task 3: bare `python` is the Windows Store stub even inside bash heredocs; use `.venv/Scripts/python.exe` for patch scripts too. In a heredoc-written test, `"\n"` must be escaped once more or it becomes a literal newline.
- Task 3: `src/app.py` now has `WhyNotOutcome(query, explained, candidates)`; `render(..., why_not=outcome)` prints the WHY NOT section after WHY EACH SONG. Refused runs and `--json`/`--tool-loop` ignore the flag.
