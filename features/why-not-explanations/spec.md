# Why-Not Explanations

## Overview

VibeFinder explains why each song it chose is on the playlist, but says nothing about the songs
it rejected. A listener who expected a particular track has no way to find out what happened to
it. This feature lets the user name a song from the catalog and get back the same kind of
explanation for why it was *not* selected.

## Requirements

- The user can name one song from the catalog alongside their request and receive an
  explanation of why that song is absent from the resulting playlist.
- The explanation must use the same scoring vocabulary the existing per-song breakdown uses, so
  a rejected song can be compared directly against a selected one.
- The explanation must state which of the following kept the song out, and must distinguish
  between them:
  - it scored lower than the songs that were selected
  - it scored well enough but lost its place to a diversity rule (a genre or artist already
    represented)
  - it was excluded by the profile's energy window
  - it was removed by one of the critic's repairs after the initial ranking
- If the named song *is* on the playlist, the system says so and reports its position rather
  than inventing a rejection reason.
- If the named song is not in the catalog at all, the system says so clearly and does not fail
  with an unhandled error.
- Song names are matched case-insensitively, and an unambiguous partial name is accepted.
- If a partial name matches more than one catalog song, the system lists the matches and asks
  the user to be more specific rather than guessing.
- The explanation is printed as its own labelled section of the existing output, consistent with
  the sections already there.
- The feature works without an API key, on the deterministic planner path.

## Out of Scope

- Explaining more than one rejected song per run.
- Any change to how songs are scored, ranked, penalised or repaired. This feature only reports
  on decisions the existing pipeline already makes.
- Suggesting how the user could reword their request to get the song included.
- Fuzzy or phonetic matching of misspelled song names beyond simple substring matching.
- Any model involvement in producing the explanation. The explanation is derived from the same
  deterministic scoring data the playlist is.
- Exposing the explanation through `--tool-loop` or `src/main.py`.
- Any change to the JSONL run log schema.

## Acceptance Criteria

- Given a request and a named catalog song that did not make the playlist, when the CLI runs,
  then the output contains a labelled section naming that song, its score, its scoring breakdown
  in the existing `+N.NN reason` form, and one stated exclusion cause from the list above.
- Given a named song that scored below the lowest-scoring selected song, when the explanation is
  printed, then it reports the score it would have needed to place.
- Given a named song whose score would have placed it but which was dropped by a diversity rule,
  when the explanation is printed, then it names the rule and the already-represented genre or
  artist responsible.
- Given a named song excluded by the profile's energy window, when the explanation is printed,
  then it reports the song's energy and the window it fell outside.
- Given a named song removed by a critic repair, when the explanation is printed, then it names
  the repair that removed it.
- Given a named song that is on the playlist, when the CLI runs, then the output states its
  position and does not assert any exclusion reason.
- Given a song name absent from the catalog, when the CLI runs, then the output says the song is
  not in the catalog, lists nothing as rejected, and the process exits without an unhandled
  exception.
- Given a partial song name matching exactly one catalog song, when the CLI runs, then that song
  is explained.
- Given a partial song name matching two or more catalog songs, when the CLI runs, then the
  output lists the candidate titles and no explanation is produced.
- Given any of the above with no `ANTHROPIC_API_KEY` set, when the CLI runs, then behaviour is
  unchanged from the API-key case.
- Running the same request and named song twice produces byte-identical output.
- The existing test suite still passes, and new tests cover each exclusion cause, the
  on-playlist case, the unknown-song case, and the ambiguous-match case.

## Open Questions

None outstanding. Two decisions were taken as the simplest viable reading of the request and
should be confirmed at review:

- The explanation reports the single most specific cause of exclusion rather than every rule the
  song failed, on the grounds that a list of causes is harder to act on than one.
- The named song is supplied as a CLI option rather than parsed out of the plain-English request,
  keeping free-text parsing out of a feature that is otherwise fully deterministic.
