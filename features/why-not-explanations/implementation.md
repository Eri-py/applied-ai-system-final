# Why-Not Explanations — Implementation Plan

## Summary

A new `--why-not TITLE` CLI option lets the user name one catalog song. After the normal run,
the output gains a labelled `WHY NOT` section. That section either gives the song's playlist
position or explains why the song is missing. The explanation uses the song's `score_song`
breakdown and one stated cause, and every part of it comes from data the deterministic
pipeline already produces.

## Approach & Key Decisions

- **New module `src/why_not.py` owns matching and cause analysis; `src/app.py` only adds the
  flag and renders.** This follows `.claude/rules/core.md` § Code organization ("one file, one
  concern"; app.py "calls into those modules rather than redefining logic inline").
  `src/recommender.py` is not touched (core.md: carried over unchanged). Its `score_song` and
  `recommend_songs` are reused as they are.
- **The one change to the agent is a reporting field.** `PlaylistResult` gains
  `exclusions: Dict[int, str]`, which maps each song id the repair loop excluded and that was
  still excluded at the end to the critic failure code that excluded it (`energy_outlier` or
  `zero_score`). `run()` fills it by comparing `state.excluded` before and after each `repair()`
  call. Scoring, ranking, penalties and repairs are unchanged, and so are the JSONL `attempt`
  and `repair` events (spec: no log-schema change). `result_to_dict` / `--json` are also left
  as they are.
- **One cause, chosen in a fixed order (spec Open Question: single most specific cause).** The
  checks run in this order and the first that matches is reported:
  1. The song is on the playlist: report its position and no cause.
  2. The run was a cold start: report `cold_start` ("not ranked: the request set no preferences,
     so the playlist was sampled for coverage"). This is a fifth outcome, added by user decision
     because none of the spec's four causes is true for an unranked run.
  3. The song is in `result.exclusions` with code `energy_outlier`: report `energy_window`, with
     the song's energy and the window `target ± ENERGY_WINDOW`.
  4. The song is in `result.exclusions` with any other code, or it appears in an earlier
     attempt's `picks` but not the final ones: report `critic_repair`, naming the failure code
     or the repair actions of the last attempt that contained the song.
  5. The final attempt had `diversify=True` and the song ranks in the top `len(picks)` of an
     undiversified `recommend_songs` over the same pool (catalog minus `exclusions`): report
     `diversity`. The rule is `artist` if a pick shares the song's artist, otherwise `genre`,
     and the report names that artist or genre.
  6. Otherwise report `lower_score`, comparing raw `score_song` scores (not diversity-adjusted
     scores) against the lowest raw score among the picks, which is the score the song needed.
- **Matching:** case-insensitive. An exact title match wins first, so a title that is also a
  substring of another title can still be picked. Otherwise substring matching is used: one hit
  is explained, several hits are listed in sorted order with no explanation, and no hits
  produce a "not in the catalog" message. The playlist run itself always goes ahead.
- **Breakdown format:** the spec asks for "the existing per-song breakdown". The existing
  `WHY EACH SONG` section prints `score_song` reasons as `- genre match: pop (+2.00)`, and the
  why-not section prints the same strings in the same way. **Determinism**, by user decision:
  the `WHY NOT` section is byte-identical across runs. The header's run id is left as it is.

## Out of Scope

- From the spec: explaining more than one rejected song per run; changing scoring, ranking,
  penalties or repairs; suggesting how to reword the request; fuzzy or phonetic matching; any
  model involvement; exposing the explanation through `--tool-loop` or `src/main.py`; changing
  the JSONL run-log schema.
- Deferred by this plan: adding the explanation to the `--json` output (the flag is ignored
  with `--json` and with `--tool-loop`); README and model card updates; a refused request
  prints no `WHY NOT` section, because no playlist exists to compare against.

## Dependencies and Configuration

None.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `src/agent.py` | edit | Add `PlaylistResult.exclusions` and fill it in `VibeAgent.run` | The final excluded ids and their causes are not exposed anywhere structured |
| `src/why_not.py` | add | `find_song` matching and `explain` cause analysis | New concern, so it gets its own module (core.md) |
| `src/app.py` | edit | `--why-not` flag and `WHY NOT` render section | app.py owns CLI parsing and rendering |
| `tests/test_agent.py` | edit | Tests for `exclusions` | Mirrors `src/agent.py` |
| `tests/test_why_not.py` | add | Matching and every cause | Mirrors `src/why_not.py` |
| `tests/test_system.py` | edit | End-to-end CLI tests for the section | Existing home of CLI tests (`offline_env` fixture) |

## Tasks

### Task 1 — Expose final exclusions on PlaylistResult

- **Objective:** Make the repair loop's final excluded songs and their causes available on the
  result, without changing behaviour.
- **Files:** `src/agent.py`, `tests/test_agent.py`
- **Details:** Add `exclusions: Dict[int, str] = field(default_factory=dict)` to
  `PlaylistResult`. In `VibeAgent.run`, inside the act/check/repair loop, take
  `before = set(state.excluded)` just before the `repair(...)` call. Afterwards, map every id
  that is newly in `state.excluded` to the `code` of the `Failure` in `verdict.failures` with
  that `song_id`. In the report section, set `result.exclusions` to only those ids still in
  `state.excluded`, because a `size_short` repair can restore a song. Do not change `repair()`,
  `check_playlist()`, the `attempt` dict, or any `logger.event` call.
- **Success criteria:**
  - A test shows that a run whose critic excludes a song (for example an `energy_outlier`;
    build a profile or stub as the existing `test_agent.py` tests do) reports that id → code
    in `result.exclusions`.
  - A test shows that a run needing no exclusions has `result.exclusions == {}`.
  - The existing `pytest` suite passes unchanged.

### Task 2 — `src/why_not.py`: matching and cause analysis

- **Objective:** Implement pure, deterministic functions that find the named song and explain
  why it is or is not on the playlist.
- **Files:** `src/why_not.py`, `tests/test_why_not.py`
- **Details:**
  - `find_song(query: str, songs: List[Dict]) -> Tuple[Optional[Dict], List[str]]`: strip the
    query and compare case-insensitively against `song["title"]`. An exact match returns
    `(song, [])`. Otherwise use substring matches: exactly one returns `(song, [])`, two or
    more return `(None, sorted titles)`, and none (or an empty query) returns `(None, [])`.
  - `@dataclass WhyNot` with `song: Dict`, `score: float`, `reasons: List[str]`,
    `position: Optional[int]`, `cause: Optional[str]` (one of `lower_score`, `diversity`,
    `energy_window`, `critic_repair`, `cold_start`) and `detail: str` (one human-readable
    sentence naming the specifics).
  - `explain(result: PlaylistResult, song: Dict, songs: List[Dict]) -> WhyNot`: compute
    `score, reasons = score_song(prefs, song, mode=prefs.get("mode"))`, where `prefs` is
    `result.profile` without keys starting with `_`. Then apply the ordered checks from
    "Approach & Key Decisions":
    - on-playlist: match on `int(song["id"])`, with a 1-based position.
    - `cold_start`: `result.cold_start`.
    - `energy_window` / `critic_repair`: from `result.exclusions`. The window is
      `profile["energy"] ± src.agent.ENERGY_WINDOW`, and the detail gives the song's energy
      and the window to 2 dp.
    - `critic_repair` from earlier attempts: match the song title against each
      `result.attempts[i]["picks"]`. If it is in an earlier attempt but not the final picks,
      name that attempt's `repairs`.
    - `diversity`: the final attempt's `diversify` is True, and the song is in the top
      `len(result.picks)` of `recommend_songs(prefs, pool, k=len(result.picks), mode=...,
      diversify=False)`, where `pool` is the catalog minus `result.exclusions`. The detail
      names the rule (`artist` / `genre`) and the represented artist or genre.
    - `lower_score`: the detail gives the song's score and the lowest raw `score_song` score
      among the picks as the score it needed. If there are no picks, say no song qualified.
  - Import only from `src.recommender` and `src.agent` (constants and types). Use no
    randomness and no model calls.
  - Tests may build a `PlaylistResult` by hand, using real catalog rows from `load_songs()`,
    so that each cause comes up deterministically.
- **Success criteria:**
  - Matching tests cover an exact match, a case-insensitive match, a unique partial match
    (for example `"gym"` → Gym Hero), an ambiguous partial match (`"night"` → Midnight Coding
    and Night Drive Loop, sorted), no match, and an empty query.
  - Each of the six outcomes (on-playlist with position, `cold_start`, `energy_window`,
    `critic_repair`, `diversity`, `lower_score`) has a test that asserts the cause and the
    specifics in `detail`: the needed score, the rule and its artist or genre, the energy and
    window, and the repair name.
  - `explain` called twice on the same inputs returns equal results.
  - `pytest` passes.

### Task 3 — `--why-not` CLI flag and WHY NOT section

- **Objective:** Wire `src/why_not.py` into the CLI as a labelled output section.
- **Files:** `src/app.py`, `tests/test_system.py`
- **Details:**
  - In `build_parser`, add `--why-not TITLE` (default `None`, help: "explain why a named
    catalog song is or is not on the playlist").
  - Give `render` an optional `why_not` argument (`None` means no section). In `main`, on the
    non-tool-loop, non-`--json` path, call `find_song(args.why_not, songs)` when the flag is
    given. If it returns a song and the run was not refused, call `explain(result, song,
    songs)`, then pass the outcome to `render`. The outcome is the `WhyNot`, the
    ambiguous-candidates list, or not-found. The exit code stays as it is.
  - Insert the section directly after `WHY EACH SONG`, headed `_rule("WHY NOT")`:
    - When explained: `  <title> by <artist> (<score:.2f>)`, then each reason as
      `       - <reason>` (the same layout as `WHY EACH SONG`), then
      `  not on the playlist: <detail>`.
    - When the song is on the playlist: `  <title> is on the playlist at position <n>.`, with no
      cause line.
    - When the name is ambiguous: `  "<query>" matches several songs; be more specific:` followed
      by `       - <title>` per candidate.
    - When the song is not found: `  "<query>" is not in the catalog.`
  - The refused path is unchanged (no section). `--json` and `--tool-loop` ignore the flag.
- **Success criteria:**
  - Using the existing `offline_env` fixture, end-to-end tests through `main([...])` cover:
    a named song that is not on the playlist (the section shows the title, the score, at least
    one `(+N.NN)` reason and a cause line); a song that is on the playlist (the position is
    shown and there is no "not on the playlist" line); an unknown name (a "not in the catalog"
    line and no exception); a unique partial name; and an ambiguous partial name (candidates
    listed, no cause line).
  - Running the same request and `--why-not` twice produces a byte-identical `WHY NOT`
    section, extracted from stdout between its rule and the next rule.
  - The parser accepts `--why-not`, and output without the flag is unchanged (the existing
    `test_system.py` tests still pass).
  - `pytest` passes.

### Task 4 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `pytest tests/test_agent.py tests/test_why_not.py tests/test_system.py` passes.
  - The full `pytest` suite passes with no skips.
