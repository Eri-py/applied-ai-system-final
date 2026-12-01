# Implementation Report — Why-Not Explanations

## Feature

- **Name:** Why-Not Explanations
- **Directory:** `features/why-not-explanations/`
- **Branch:** `feature/why-not-explanations` (base: `main`)

## Tasks

| # | Task | Outcome |
|---|------|---------|
| 1 | Expose final exclusions on PlaylistResult | completed |
| 2 | `src/why_not.py`: matching and cause analysis | completed |
| 3 | `--why-not` CLI flag and WHY NOT section | completed |
| 4 | Regression test run | completed (no files changed, no commit) |

## Files changed

Derived from `git diff --name-status main...feature/why-not-explanations`, excluding workflow
artifacts.

**Added by this plan's tasks**
- `src/why_not.py`
- `tests/test_why_not.py`
- `features/why-not-explanations/implementation.md` (plan commit)

**Edited by this plan's tasks**
- `src/agent.py`
- `src/app.py`
- `tests/test_agent.py`
- `tests/test_system.py`

**Added in the spec commit `27da523`, which predates plan execution**
- `features/why-not-explanations/spec.md`
- `.claude/agents/implementer.md`, `.claude/agents/reviewer.md`
- `.claude/commands/applyReview.md`, `bootstrap.md`, `executePlan.md`, `generateFeatureSpec.md`,
  `generateImplementationPlan.md`, `refreshDocs.md`, `submitForPullRequest.md`
- `.claude/rules/core.md`, `.claude/settings.json`
- `.claude/skills/README.md`, `.claude/skills/grill-me/SKILL.md`,
  `.claude/skills/grill-me/agents/openai.yaml`
- `docs/crash_briefing.md`, `docs/talk_notes.md`
- `.gitignore` (edited)

## Tests

| File | New tests | Covers |
|------|-----------|--------|
| `tests/test_agent.py` | 2 | `PlaylistResult.exclusions` records a critic exclusion (via a stubbed `check_playlist`) and is empty when no repair excludes anything |
| `tests/test_why_not.py` (new) | 17 | `find_song` matching (exact, case-insensitive, unique and ambiguous partial, no match, empty query, exact match winning over a substring match) and every `explain` outcome: on-playlist position, cold start, energy window, critic repair (exclusion code and earlier attempt), diversity (artist and genre rules), lower score (with and without picks), and determinism |
| `tests/test_system.py` | 8 | End-to-end `--why-not` through `main()` offline: parser flag, song not on the playlist, song on the playlist, unknown name, unique partial match, ambiguous partial match, a byte-identical section across runs, and no section without the flag or on a refused request |

All 312 tests pass, with none skipped.

## Commits

`main..feature/why-not-explanations`:

- `27da523` Add feature spec for why-not explanations (pre-existing)
- `912722c` Add implementation plan
- `83bff6b` Task 1: Expose final exclusions on PlaylistResult
- `9da9ae1` Task 2: src/why_not.py: matching and cause analysis
- `ee2eeb3` Task 3: --why-not CLI flag and WHY NOT section

## Notable events

- The plan ran on the existing branch `feature/why-not-explanations`, at the user's choice,
  because the spec had not been merged to `main`. This is why the spec commit and its
  `.claude/`, `docs/` and `.gitignore` additions appear in the diff against `main`.
