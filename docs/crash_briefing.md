# Crash briefing — read this, then present

## The command that works (verified 2 minutes ago, no API key needed)

```
cd "C:\Users\eriol\Desktop\Projects\Foundations Of AI Engineering\applied-ai-system-final"
.venv\Scripts\activate
python -m src.app "my girlfriend dumped me"
```

Other things you can run if asked:

```
python -m src.app "something for the gym"       # different request, different profile
python -m pytest -q                             # 285 passed
python -m evaluation.run_eval                   # 29 labelled cases + 3 experiments
```

**The line in the output that needs explaining.** It prints:

```
planner: offline (deterministic planner; no ANTHROPIC_API_KEY found)
```

Say: *"That's by design — there's a deterministic planner backend so the system runs and the
evaluation reproduces without an API key. With a key set, Claude does the planning instead."*
Do **not** apologize for it. It's the strongest design decision in the project.

---

## What the project is, in 30 seconds

Module 3 was **VibeFinder 1.0**: you hand-wrote a Python dict of your taste
(`{"mood": "melancholy", "energy": 0.3}`), it scored 22 songs and ranked them.

**VibeFinder 2.0** takes *plain English* instead — "my girlfriend dumped me" — and figures out
the profile itself, builds the playlist, checks its own work, fixes what it got wrong, and
prints how much you should trust the result.

---

## How it works — the five stages

Walk the output on screen top to bottom; the sections *are* the pipeline.

1. **Retrieve** (`src/retrieval.py`) — BM25 search over **14 written listening notes**. This is
   the load-bearing idea: the song catalog knows a track's tempo, but *nothing in it says which
   tempo a rainy Sunday wants*. The notes do.
2. **Plan** (`src/llm.py`) — the retrieved note plus the request become a structured profile
   (mood, energy, bpm, mode). Claude does this, or the deterministic planner does.
3. **Act** (`src/agent.py`) — **Module 3's scorer, unchanged**, ranks the catalog. Say this out
   loud: the original project is still in there doing its job, not thrown away.
4. **Check and repair** (`src/agent.py`) — a critic tests what no single song score can express:
   a repeated artist, one genre flooding the list, a song outside the energy window, running
   time vs. a requested duration, whether the energy arc matches the request. Each failure has
   one narrow registered repair. Bounded at **five attempts**, so an impossible constraint
   reports failure instead of looping forever.
5. **Report** (`src/confidence.py`) — confidence from four measured components, plus every
   repair it made, plus a JSONL run log the evaluation harness reads back.

**The one architectural sentence worth memorizing:**

> "A model does exactly two jobs — free text into a profile, and the closing paragraph.
> Retrieval, scoring, ranking, checking and repairing are all deterministic Python. The parts
> that must be reproducible don't call a model; the parts a model is genuinely better at don't
> pretend to be deterministic."

That's why `"music for the gym"` returns a byte-identical playlist every time, and why the
repairs can be unit-tested.

---

## The demo narration (what to say while it renders)

> "There is no musical word in that sentence. No genre, no mood, not even the word 'song'.
> What answers it is retrieval over written listening notes — one of which says people in
> distress reliably choose sad music, and that substituting cheerful songs makes the output
> *worse while appearing kind*. Reading that note is why this never offers a metal track."

Then point at three things on screen:
- **RETRIEVED NOTES** — `8.23 Heartbreak, grief...` — it shows its source and the match score.
- **DERIVED PROFILE** — with a `why:` line. It explains where each value came from.
- **CONFIDENCE 0.77 HIGH** — four measured components, and on a vague request like
  `"play me something good"` it refuses to fake precision instead of guessing.

---

## If asked "what's the point of `--tool-loop`?"

`src/tool_loop.py` is the *opposite* design — a real Claude tool-use loop where the model picks
which of four tools to call and decides when the playlist is good enough. It's there so the two
architectures can be **compared with numbers rather than argued about**. (Needs an API key.)

---

## If asked about the agent harness (`.claude/`)

Honest answer, say it without flinching:

> "The harness — implementer and reviewer subagents, the spec → plan → execute → review
> pipeline — I built on the Module 1 project. On this one I ran the same loop myself in one
> long session. It's in this repo now and the next feature goes through it."

Then pivot straight to the payoff, which is the real story:

> "Eight defects in this build. Every one found by **running it and reading the output**, not by
> reading the code — the tests passed the whole time. One was invisible in the source. One was
> run ids colliding so a log got silently overwritten, caught by CI. And the last one was the
> docs themselves: the defect count was stated inconsistently in seven places. Same class of
> bug every time — nobody had compared the artifact to reality."

---

## Closing line

> "The system critiques its own playlists and publishes a confidence. I built a reviewer agent
> that critiques my code and can't approve its own findings. Same idea twice — don't trust
> output you haven't checked, including your own."
