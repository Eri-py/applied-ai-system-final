# Review — Why-Not Explanations

## Verdict

The implementation is close to the spec and follows the plan. The `--why-not` flag, the `WHY NOT`
section, the matching rules, the on-playlist, unknown and ambiguous cases, and the new
`PlaylistResult.exclusions` field all work. The full suite passes (312 passed, run with
`.venv/Scripts/python.exe -m pytest`). There is one blocker. When diversity is on, a song can
lose its place to the diversity penalty without being in the undiversified top `k`. `explain`
then falls through to `lower_score` and prints a false comparison. A real offline CLI run
reproduces it:

```
$ VIBEFINDER_OFFLINE=1 python -m src.app "relaxed ambient" --why-not "Library Rain" --no-log
  Library Rain by Paper Lanterns (2.41)
  not on the playlist: its score 2.41 is below the 2.11 the lowest-scoring pick needed.
```

Library Rain is lofi, and Focus Flow (also lofi) is on the playlist. The real cause is the genre
diversity rule, and 2.41 is not below 2.11. A sweep of generated `"<mood> <genre>"` requests
through the real agent found 6 such contradictions. The fix is small (see B1).

## Acceptance Criteria

- **Labelled section with title, score, breakdown and one cause: MET.**
  `src/app.py:57-72` renders `_rule("WHY NOT")`, `title by artist (score)`, the reasons and
  `not on the playlist: <detail>`. Breakdown lines use the same `- reason (+N.NN)` layout as
  `WHY EACH SONG` (`src/app.py:153-158`), which is how the plan reads the spec's "`+N.NN reason`
  form". Tested by `tests/test_system.py` `test_why_not_explains_a_song_left_off`.
- **Below the lowest selected song, reports the needed score: PARTIAL.** `src/why_not.py:106-113`
  reports the lowest raw pick score. When diversity displaced the song, it states a false
  inequality instead (B1).
- **Diversity rule names rule and genre/artist: PARTIAL.** `src/why_not.py:90-104` handles songs
  in the undiversified top `k`. It misses songs outside that top `k` that the penalty still
  displaced (B1), and the genre fallback does not check that the genre is actually on the
  playlist (S1). Tested by `tests/test_why_not.py` `test_diversity_names_rule_and_artist` and
  `test_diversity_falls_back_to_genre_rule`.
- **Energy window reports energy and window: MET.** `src/why_not.py:63-72` and
  `src/agent.py:735-741,762-763`. Tested by `test_energy_window` and
  `tests/test_agent.py` `test_run_reports_the_exclusions_the_critic_caused`.
- **Critic repair names the repair: MET.** `src/why_not.py:73-88`. Tested by
  `test_critic_repair_from_exclusion_code` and `test_critic_repair_from_earlier_attempt`.
- **On-playlist states position and no cause: MET.** `src/why_not.py:51-54`, `src/app.py:65-66`.
  Tested by `test_why_not_reports_the_position_of_a_picked_song`.
- **Unknown song: MET.** `src/why_not.py:39` returns `(None, [])`, and `src/app.py:63-64`
  prints "is not in the catalog". Exit code 0. Tested by `test_why_not_unknown_name_is_reported`.
- **Unique partial name: MET.** `src/why_not.py:36-38`. Tested by `test_unique_partial_match` and
  `test_why_not_accepts_a_unique_partial_name`.
- **Ambiguous partial name: MET.** `src/why_not.py:39`, `src/app.py:60-62`. Tested by
  `test_ambiguous_partial_match_lists_sorted_titles` and
  `test_why_not_lists_candidates_when_ambiguous`.
- **No API key gives the same behaviour: MET.** `src/why_not.py` has no model or backend
  dependency and reads only the finished `PlaylistResult`. The CLI tests run under `offline_env`.
- **Byte-identical output: MET (WHY NOT section only, by recorded user decision).**
  `test_why_not_section_is_byte_identical_across_runs`.
- **Existing suite passes, and new tests cover each cause and case: MET.** 312 passed. Each
  cause, plus on-playlist, unknown and ambiguous, has a test. The diversity/lower_score boundary
  has a gap (S2).

The two planning decisions are reflected correctly: the `cold_start` outcome
(`src/why_not.py:56-61`, `test_cold_start`) and the section-only determinism check.

## Scope

The diff matches the plan's Files Changed table: `src/agent.py`, `src/why_not.py`, `src/app.py`,
`tests/test_agent.py`, `tests/test_why_not.py`, `tests/test_system.py`. The `src/agent.py`
change only adds a reporting field. `repair()`, `check_playlist()`, the `attempt` dict and the
logger events are untouched, as the spec requires. `src/recommender.py`, `src/main.py` and
`data/songs.csv` are unchanged (core.md). The `.claude/`, `docs/` and `.gitignore` changes come
from the spec commit and are outside this feature's scope. As the plan intends, the flag is
ignored silently with `--json`, `--tool-loop` and on a refused request.

## Blockers

#### B1 — Diversity-displaced songs are misreported as `lower_score` with a false comparison

- **File:** `src/why_not.py:90-113`
- **Issue:** The diversity check only fires when the song is in the undiversified top `len(picks)`.
  The greedy penalty can also promote a lower-scoring song from another genre over a song ranked
  just outside that top `k`. That song then gets `lower_score` with "its score 2.41 is below the
  2.11", which is false. This is reproducible via the CLI: `"relaxed ambient" --why-not "Library Rain"`.
- **Fix:** When the final attempt was diversified, classify as `diversity` if the song's raw score
  is greater than `needed` (the lowest raw pick score) and its artist or genre is on the
  playlist. Alternatively, keep the existing top-`k` test and add this condition with `or`.
  Compute `needed` once, before the diversity branch.
- **Decision:** Accepted — addressed in "Address B1: diversity-displaced songs misreported as lower_score"

## Suggestions

#### S1 — Genre fallback names a genre without checking that it is represented

- **File:** `src/why_not.py:95-98`
- **Issue:** If no pick shares the artist, the rule defaults to `genre` and names the song's own
  genre, even when no pick has that genre. The detail would then say "<genre> was already
  represented" when it was not.
- **Fix:** Check `any(p["genre"].lower() == song["genre"].lower() ...)` for the genre rule. If
  neither the artist nor the genre is represented, fall through to `lower_score`.
- **Decision:** Accepted — addressed in "Address S1: genre fallback names an unrepresented genre"

#### S2 — No test covers the diversity/lower_score boundary with diversify on

- **File:** `tests/test_why_not.py:140-146`
- **Issue:** `test_lower_score_states_needed_score` builds its result with `diversify=False`, so
  the case in B1 (diversified run, song outside the undiversified top `k` but above the lowest
  pick) is never exercised.
- **Fix:** Add a regression test. Either hand-build a diversified result where a same-genre song
  scores above the lowest pick and assert `cause == "diversity"`, or add an end-to-end test for
  `"relaxed ambient" --why-not "Library Rain"` that asserts the cause line does not say "below".
- **Decision:** Accepted — addressed in "Address S2: regression test for the diversity/lower_score boundary"

## Nitpicks

#### N1 — `lower_score` detail wording is awkward

- **File:** `src/why_not.py:111-113`
- **Issue:** "its score 0.02 is below the 1.28 the lowest-scoring pick needed" is hard to read,
  and it implies the pick needed the score rather than this song.
- **Fix:** Reword, for example: "its score 0.02 is below 1.28, the lowest score on the playlist,
  which it needed to place."
- **Decision:** Accepted — addressed in "Address N1: clearer lower_score wording"

#### N2 — `--why-not` orchestration lives in `app.py`

- **File:** `src/app.py:48-54,357-361`
- **Issue:** `WhyNotOutcome` and `_why_not_outcome` (find, then explain) are a small piece of
  logic in the CLI module. core.md wants `app.py` to call into modules rather than hold logic.
- **Fix:** Optionally move `WhyNotOutcome` and the find/explain step into `src/why_not.py` as one
  `why_not(query, result, songs)` function, and keep only rendering in `app.py`.
- **Decision:** Declined — The code is thin glue, already delegates to `find_song`/`explain`, and moving it adds churn for little gain.

## Tests

- **Added:** 2 agent tests for `exclusions` (`tests/test_agent.py:475-495`), using a stubbed
  `check_playlist` because no stock request triggers an exclusion. Also 17 unit tests in
  `tests/test_why_not.py`, covering every match case and all six outcomes plus determinism, and
  8 CLI tests in `tests/test_system.py`, covering parser, explained, on-playlist, unknown,
  partial, ambiguous, byte-identity and absence without the flag or on refusal.
- **Gaps:** the diversified `lower_score`/`diversity` boundary (S2). `energy_window` and
  `critic_repair` are only exercised end-to-end through stubs or hand-built results, which is
  acceptable given the learnings note that no stock request triggers them.
- **Fragility:** `test_why_not_reports_the_position_of_a_picked_song` depends on two offline runs
  producing the same first pick. That is deterministic today, so this is fine. `_why_not_section`
  splits on `"--- WHY NOT "` and `"\n--- "`, so it depends on the `_rule` format.

## Recommended Decisions

- **B1** — Accept — The fix is small, and it stops the tool from printing a false statement about a reachable real run.
- **S1** — Accept — It is a one-line guard that keeps the diversity detail truthful, and it fits naturally with the B1 fix.
- **S2** — Accept — A regression test for B1 is cheap and would have caught the bug.
- **N1** — Accept — It is a string-only change that makes the most common explanation readable.
- **N2** — Decline — The code is thin glue, already delegates to `find_song`/`explain`, and moving it adds churn for little gain.
