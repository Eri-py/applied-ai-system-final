# Learnings

- Run tests with `.venv/Scripts/python.exe -m pytest` — bare `python` resolves to the Windows Store stub on this machine.

- Task 1: No stock offline request triggers a critic exclusion (probed 9 requests), so tests
  stub `src.agent.check_playlist` via monkeypatch to return one `energy_outlier` Failure.
  `PlaylistResult.exclusions` is `{song_id: code}`, filtered to ids still in `state.excluded`.
