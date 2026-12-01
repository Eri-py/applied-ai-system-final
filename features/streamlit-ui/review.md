# Review — Streamlit UI

## Verdict

The implementation largely satisfies the spec. `streamlit_app.py` runs the agent the same way the
CLI does, shows the planner line, the playlist, the reasons and the confidence up front, and puts
the six detail sections in collapsed expanders. The refusal, fallback and unresolved banners are
all in place. Parity with the CLI is enforced by a test. Moving `WhyNotOutcome` into
`src/why_not.py` is clean and does not change the CLI's output. All 331 tests pass. There is one
blocker. The "Find songs" button is not disabled while a run is in progress, so a second click
during a run starts another run. This breaks an explicit acceptance criterion, and the mockup's
"controls locked" running state. The app's `load_dotenv()` also leaks the real
`ANTHROPIC_API_KEY` from `.env` into the test process for every test that runs after the
Streamlit tests. It is harmless today, but it is worth closing.

## Acceptance Criteria

- **Start command opens an empty box and a disabled button:** MET.
  `README.md:176-178` documents `streamlit run streamlit_app.py`. The button is disabled by
  `disabled=not request.strip()` at `streamlit_app.py:136`. Tested by
  `tests/test_streamlit_app.py:38`.
- **Progress indicator, and the button cannot be pressed again during the run:** PARTIAL. The
  spinner is shown (`streamlit_app.py:139`). The button is never disabled during the run, though
  (see B1).
- **UI and CLI give the same songs, order and scores offline:** MET. `run_agent` at
  `streamlit_app.py:21-30` mirrors `src/app.py` `main()`. Parity is tested against `--json` at
  `tests/test_streamlit_app.py:45`.
- **Planner line, playlist fields, `reason (+N.NN)` and overall confidence are visible:** MET.
  See `streamlit_app.py:97`, `:107-122` and `:109`. The playlist shows title, artist, genre,
  length, score and per-song confidence.
- **Notes, profile, agent loop, confidence and summary are collapsed and show the CLI's
  content:** MET. See `streamlit_app.py:54-88`, all `expanded=False`. Tested at
  `tests/test_streamlit_app.py:101`.
- **Song count N gives the `-k N` size:** MET. See `streamlit_app.py:128` and `:142`. Tested
  with N=3 at `tests/test_streamlit_app.py:62`.
- **The chosen mode shows in the derived profile:** MET. See `streamlit_app.py:129` and
  `:143`. Tested at `tests/test_streamlit_app.py:136`.
- **The offline switch with a key set reports the forced offline planner:** MET. See
  `streamlit_app.py:130` and `:26`. The test at `tests/test_streamlit_app.py:144` removes the
  key instead of setting one. It still proves the `forced` suffix, because that suffix comes
  only from `force_offline`.
- **A why-not title gives a collapsed section with the CLI's four outcomes:** MET. See
  `streamlit_app.py:33-52`. The section uses the shared `why_not_outcome`
  (`src/why_not.py:129`). Three of the four outcomes are tested. "On the playlist at position N"
  is not tested in the UI (see Tests).
- **No why-not title means no why-not section:** MET. See `streamlit_app.py:49`. Tested at
  `tests/test_streamlit_app.py:106`.
- **Unresolved constraints give a visible warning above the playlist:** MET. See
  `streamlit_app.py:100-102`, before the subheader at `:110`. Tested at
  `tests/test_streamlit_app.py:75`.
- **A model fallback gives a visible notice with its reason:** MET in code, at
  `streamlit_app.py:98-99`. It is untested (see Tests).
- **A refusal shows the message and the guardrail code, with no playlist:** MET. See
  `streamlit_app.py:92-95`. Tested at `tests/test_streamlit_app.py:67`.
- **10 songs with every section expanded can be reached by scrolling:** MET. Streamlit's main
  column scrolls by default, and there are no fixed-height containers.
- **No `ANTHROPIC_API_KEY` means the deterministic planner:** MET. It goes through
  `build_backend`, which is unchanged.
- **The suite passes and the CLI's output is unchanged:** MET. 331 passed locally. The only
  change in `src/app.py` is the import swap (`src/app.py:31`, `:339`). The `test_system.py`
  output tests still pass.

## Scope

The diff matches the plan's Files Changed table. `spec.md` and
`ui-mocks/vibefinder-ui-mockup.html` also appear, from the pre-existing spec commit `39ab2ce`.
That is expected, because the plan ran on the spec branch. Nothing is out of scope. The
`WhyNotOutcome` move is the planned Task 1, and it is justified by the second caller.

## Blockers

#### B1 — Run button stays clickable during a run, so a second click starts another run

- **File:** `streamlit_app.py:136-147`
- **Issue:** The button is disabled only when the request is empty. Streamlit does not lock
  widgets while the script runs. A click during the spinner queues a rerun in which `clicked` is
  `True` again, so the agent runs a second time. On the live path, that is a second API call.
  This contradicts the acceptance criterion "the run button cannot be pressed again during that
  time" and the mockup's "Running — controls locked" state. The plan's premise ("Streamlit blocks
  the script while it runs") is incorrect.
- **Fix:** Pass an `on_click` callback that sets `st.session_state["running"] = True`. Render
  the button with `disabled=not request.strip() or st.session_state.get("running", False)`, and
  ideally disable the request box and sidebar widgets the same way. In the `if clicked` branch,
  clear the flag in a `finally` and call `st.rerun()`. Add an `AppTest` test that stubs
  `run_agent` or `VibeAgent.run` and asserts the flag is `True` while it executes.
- **Decision:** Accepted — addressed in "Address B1: lock the run button while a run is in progress"

## Suggestions

#### S1 — `load_dotenv()` leaks the real API key into the rest of the test session

- **File:** `streamlit_app.py:17`, `tests/test_streamlit_app.py:18-21`
- **Issue:** Every `AppTest` run executes `load_dotenv()`. That writes `.env`'s
  `ANTHROPIC_API_KEY` into `os.environ` outside monkeypatch's control. I confirmed this with a
  scratch script: the key is absent before `AppTest.run()` and present after it. Every test
  module that runs after `test_streamlit_app.py` (`test_system.py`, `test_tool_loop.py`,
  `test_why_not.py`) then sees a real key. Today they all force offline, so nothing breaks. A
  future test that relies on "no key" would silently call the API, or fail only on a developer
  machine. The learnings note that "a local key never reaches the test suite" is wrong.
  `load_dotenv` adds any variable that is not already set.
- **Fix:** In the autouse `offline_env` fixture, patch `dotenv.load_dotenv` to a no-op, as
  `test_offline_toggle_forces_offline` already does. Alternatively, `delenv` the key in the
  fixture and restore it on teardown.
- **Decision:** Accepted — addressed in "Address S1: keep .env out of the test session"

#### S2 — The model-fallback notice is untested

- **File:** `tests/test_streamlit_app.py` (missing), `streamlit_app.py:98-99`
- **Issue:** The spec has an acceptance criterion for the fallback notice, but no test drives a
  `degraded` result. A typo in `degrade_reason` or the condition would go unnoticed.
- **Fix:** Add a test that wraps or monkeypatches `VibeAgent.run` (or `run_agent`) to return a
  result with `degraded=True` and a reason, then asserts that `at.info[0].value` contains both
  the notice and the reason.
- **Decision:** Accepted — addressed in "Address S2: test the model-fallback notice"

## Nitpicks

#### N1 — The refusal shows "(guardrail: )" when there is no code

- **File:** `streamlit_app.py:93-94`
- **Issue:** The CLI omits the guardrail line when `result.guardrail` is missing or has no code
  (`src/app.py:74-75`). The UI always appends `(guardrail: {code})`, even when the code is empty.
- **Fix:** Append the suffix only when `code` is truthy.
- **Decision:** Accepted — addressed in "Address N1: omit an empty guardrail code from the refusal"

#### N2 — Summary and Confidence expanders render empty when there is no data

- **File:** `streamlit_app.py:80-88`
- **Issue:** The CLI skips these sections when `result.confidence` or `result.summary` is falsy.
  The UI shows an expander that opens to nothing.
- **Fix:** Wrap each expander in `if result.confidence:` and `if result.summary:`.
- **Decision:** Accepted — addressed in "Address N2: skip empty Summary and Confidence sections"

#### N3 — The parity test uses `rows.index(row)` instead of `enumerate`

- **File:** `tests/test_streamlit_app.py:51-53`
- **Issue:** `rows.index(row)` inside a `zip` loop finds the position indirectly, and it is
  quadratic. `enumerate` states the intent directly.
- **Fix:** Use `for i, (row, song) in enumerate(zip(rows, expected), start=1):` and assert
  `f"**{i}. {song['title']}**" in row`.
- **Decision:** Accepted — addressed in "Address N3: use enumerate in the parity test"

#### N4 — The mode test does not check `at.exception`

- **File:** `tests/test_streamlit_app.py:136-141`
- **Issue:** Unlike the other tests, this one does not assert `not at.exception` after the
  click. A crash would surface only as a confusing unpacking error on `(box,)`.
- **Fix:** Add `assert not at.exception` after the click.
- **Decision:** Accepted — addressed in "Address N4: check for exceptions in the mode test"

## Tests

- **Added:** 13 `AppTest` tests in `tests/test_streamlit_app.py` and 3 `why_not_outcome` tests
  in `tests/test_why_not.py`. The full suite passes: 331 tests in about 2 seconds, with no skips.
- **Strong points:** the parity test checks against the CLI's `--json`. The unresolved-warning
  test stubs `check_playlist` instead of faking the whole result. The why-not query is pinned to
  its run, and that is tested too.
- **Gaps:**
  - No test covers the degraded/fallback notice (S2).
  - Nothing checks the button state during a run (B1).
  - No UI test covers why-not for a song that is on the playlist ("position N"). The shared
    `why_not_outcome` and the CLI tests cover the logic, so this matters little.
  - No test covers a 10-song playlist, which is acceptable because Streamlit handles scrolling.
- **Fragility:**
  - Tests find widgets by index (`text_input[1]`, `selectbox[1]`, `toggle[0]`). Reordering the
    sidebar would break them in confusing ways. Looking widgets up by `key=` would be sturdier,
    but this is not raised as a finding.
  - The environment leak in S1 makes the outcome of later tests depend on the developer's
    `.env`.

## Recommended Decisions

- **B1** — Accept — An explicit acceptance criterion and the mockup's running state require
  locked controls. The session-state flag is a small, standard Streamlit pattern.
- **S1** — Accept — It is a one-line fixture change that stops a real key from leaking across
  the test session.
- **S2** — Accept — It is the only banner acceptance criterion without a test, and the stub is
  cheap.
- **N1** — Accept — It is a trivial conditional that matches the CLI's behaviour.
- **N2** — Accept — It is a trivial guard that matches the CLI and avoids empty sections.
- **N3** — Accept — It is a one-line readability fix in a test.
- **N4** — Accept — It is a one-line assert that gives a clearer failure.
