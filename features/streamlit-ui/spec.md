# Streamlit UI

## Overview

VibeFinder can only be used from the command line, which makes it hard to demo. This feature
adds a single-page local web UI, built with Streamlit, where a user types a request and sees the
explained playlist the CLI already produces, with the same settings the CLI exposes.

## Requirements

- The UI runs locally and is started with a single command.
- The page has a text box for the plain-English request and a button that runs it. The button
  cannot be pressed while the request box is empty.
- The UI produces the same playlist as the CLI for the same request and settings.
- The page offers these settings alongside the request:
  - the number of songs (1–10), defaulting to letting the planner decide, as the CLI does
    without `-k`
  - the scoring mode, chosen from the CLI's existing modes, defaulting to letting the planner
    decide, as the CLI does without `--mode`
  - an offline switch that forces the deterministic planner, matching `--offline`
  - an optional song title, matching `--why-not`
- While a run is in progress, the user sees that it is working and cannot start another run.
- After a run, the page always shows, without any extra click:
  - which planner produced the run, as the CLI's planner line does
  - the playlist, with each song's title, artist, genre, length, score and per-song confidence
  - each song's reasons, in the same `reason (+N.NN)` breakdown the CLI prints
  - the overall confidence value and band
- The following are available in sections that start collapsed and can be expanded:
  - the why-not explanation, only when a song title was entered
  - the retrieved notes
  - the derived profile, including the planner's rationale and any clamp notes
  - the agent loop: each attempt, its failures and its repairs
  - the confidence components and notes
  - the summary
- The why-not section covers the same outcomes as the CLI: a song not on the playlist with its
  cause, a song on the playlist with its position, a name not in the catalog, and an ambiguous
  name listing its candidates.
- When the playlist was produced but constraints were left unresolved, the page shows a visible
  warning listing them above the playlist, not only inside the collapsed agent loop.
- When the model call failed and the offline planner was used instead, the page shows a visible
  notice with the reason.
- When a guardrail refuses the request, the page shows the CLI's refusal message and guardrail
  code in place of any results.
- The page scrolls, so a full playlist and any expanded sections remain reachable.
- The UI works without an API key, on the deterministic planner path.
- The existing CLI keeps working unchanged.

## UI Mockup

[`ui-mocks/vibefinder-ui-mockup.html`](../../ui-mocks/vibefinder-ui-mockup.html) shows five
states: first load, running, result, unresolved constraints with a model fallback, and refused.
The mockup is the target look. The Streamlit build should follow its layout and content, but it
does not need to match it pixel for pixel.

## Out of Scope

- The `--tool-loop` (model-driven) path, the `--no-retrieval` ablation and `--json` output.
- Deployment or hosting. The UI runs locally only.
- User accounts, saved playlists, run history or any state kept between page loads.
- Audio playback, album art or links to streaming services.
- Editing the catalog or the notes from the UI.
- Any change to how songs are scored, ranked, checked or repaired, or to the CLI's output.
- Any change to the run-log format.
- Mobile-specific layouts beyond what Streamlit provides by default.

## Acceptance Criteria

- Given the project's dependencies are installed, when the documented start command is run, then
  the UI opens in a browser showing an empty request box and a disabled run button.
- Given a request is typed, when the run button is pressed, then a progress indicator is shown
  until the playlist appears, and the run button cannot be pressed again during that time.
- Given the same request and settings, when the UI and the CLI are both run offline, then they
  list the same songs in the same order with the same scores.
- Given a run completes, then the planner line, the playlist (title, artist, genre, length,
  score, per-song confidence), each song's `reason (+N.NN)` breakdown, and the overall
  confidence value and band are visible without expanding anything.
- Given a run completes, then the retrieved notes, derived profile, agent loop, confidence
  breakdown and summary each appear as a section that starts collapsed and shows the CLI's
  content for that section when expanded.
- Given the song count is set to N, when a request is run, then the playlist has the size the CLI
  produces with `-k N`.
- Given a scoring mode is chosen, when a request is run, then the derived profile shows that
  mode, matching the CLI with `--mode`.
- Given the offline switch is on and an API key is set, when a request is run, then the planner
  line reports the forced offline planner.
- Given a why-not song title is entered, when a request is run, then a collapsed why-not section
  appears that shows, when expanded, the same explanation the CLI's `--why-not` gives for that
  title: cause, on-playlist position, not-in-catalog message, or ambiguous candidates.
- Given no why-not title is entered, when a request is run, then no why-not section appears.
- Given a run that leaves constraints unresolved, then a visible warning above the playlist lists
  each unresolved failure.
- Given a run where the model call failed and the planner fell back, then a visible notice states
  the fallback and its reason.
- Given a request a guardrail refuses, then the page shows the refusal message and guardrail code
  and no playlist.
- Given a playlist of 10 songs with every section expanded, then all of the content can be
  reached by scrolling the page.
- Given no `ANTHROPIC_API_KEY` is set, when any request is run, then the UI works on the
  deterministic planner.
- Given this feature is merged, then the existing test suite still passes and the CLI's output is
  unchanged.

## Open Questions

None.
