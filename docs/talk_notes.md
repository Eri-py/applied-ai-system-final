# Talk notes — 6 minutes

Two halves: **the setup I drive Claude with**, then **what it produced on this project**.
Everything below is real and on disk. Nothing is staged.

**Before you start:** two terminals open, both in `applied-ai-system-final`.
Terminal A for the demo (`.venv\Scripts\activate` already run). Terminal B for `git log`.
Have `.claude/agents/reviewer.md` open in the editor, ready to scroll.

---

## 0:00 — 0:30 · Open

> "I didn't improve this project by asking Claude to improve it. I improved it by building a
> harness that makes Claude work the way a team works — plan, implement, review, apply — and
> then pointing it at an earlier project. I'll show you the harness first, then what it found."

---

## 0:30 — 2:30 · Part 1: the multi-agent setup

Show `.claude/` in the editor or `ls .claude`:

```
.claude/
  agents/      implementer.md, reviewer.md
  commands/    7 slash commands
  rules/       core.md
  skills/      grill-me
```

**Three things to say, in this order:**

1. **Two agents with different jobs and different models.**
   - `implementer` — Sonnet. Executes *one* task from a plan. Has an explicit rule: if it
     needs to touch a file the task didn't list, it **stops and reports** instead of
     expanding scope.
   - `reviewer` — Opus. Reads the spec, the plan and the branch diff, and writes `review.md`.
     It is **advisory and cannot edit code** — that's a hard rule in the file.
   - Point at the cost logic: the expensive model judges, the cheaper model types.

2. **The pipeline.** `generateFeatureSpec` → `generateImplementationPlan` → `executePlan`
   → `applyReview` → `refreshDocs` → `submitForPullRequest`.
   The key one is `executePlan`: it's an **orchestrator**, spawning one `implementer` per
   task and carrying a `learnings.md` forward between them, so task 4 knows what broke in
   task 2.

3. **The reviewer can't mark its own homework.** Scroll to the report template in
   `reviewer.md` — every finding gets `Decision: — _(pending)_`, and the agent is forbidden
   from filling it in. *I* triage; `/applyReview` then applies only what I accepted.
   Plus `rules/core.md`, which both agents are bound to — including "never push to main,
   and a one-time go-ahead is not standing permission."

> **Honest line, say it out loud:** "This harness was built on the Module 1 project. On
> VibeFinder I ran the same loop myself in one long session rather than through the agents —
> so what you're about to see is the loop's *discipline* applied by hand. The payoff is the
> same, and it's the reason I trust the result."

---

## 2:30 — 5:00 · Part 2: what that discipline did to VibeFinder

**Terminal B — the shape of the work:**

```
git log --oneline | head -21
```

> "21 commits on top of the CodePath starter. Notice there's no commit called 'improvements'.
> Each one is a feature or a fix with a reason."

**The one-line summary of the extension** (README comparison table, line 63):

| | 1.0 (Module 3) | 2.0 |
|---|---|---|
| Input | a Python dict you edit by hand | plain English |
| Quality control | trust the score | a critic checks the plan, the agent repairs what fails |
| Evidence | 16 unit tests | **285 tests, 29 labelled eval cases, 3 experiments** |

**Terminal A — the live demo.** One command:

```
python -m src.app "my girlfriend dumped me"
```

While it renders, say:

> "There is no musical word in that sentence. No genre, no mood, not even 'song'. What
> answers it is a retrieval layer over 14 written listening notes — one of which says people
> in distress reliably choose sad music, and that substituting cheerful songs makes the
> output *worse while appearing kind*. Reading that note is why this never offers a metal
> track."

Then point at the two things on screen:
- the retrieved note, with its BM25 score — **the system shows its source**
- the confidence bar — **0.77 HIGH**, four measured components, and on a cold start it
  refuses to fake precision rather than guessing.

*Backup if the API key isn't loaded:* it falls back to the deterministic offline planner and
still runs — say "that's by design, the system has a no-API path so the evaluation is
reproducible" and carry on. Nothing to fix live.

---

## 5:00 — 6:00 · Close: the finding that justifies the whole method

> "Eight defects across this build. Every one was found by **running the thing and reading
> its output**, not by reading the code — the tests passed the whole time."

Two worth naming:

- A retrieval bug that was **invisible in the code** and only showed up in printed output.
- Run ids colliding, so one run silently overwrote another's log — caught by **CI**, not by me.

And the one from the last session:

> "At the end I audited the docs against the code, and the defect count was stated
> inconsistently in **seven different places** — six, seven, and four. The true number was
> eight. The README's own table already had seven rows while its prose said six. That's the
> same class of bug as everything else: it existed because nobody compared the artifact to
> reality. So the last thing I did was compare them."

**Final line:**

> "The system critiques its own playlists and publishes a confidence. I built a reviewer
> agent that critiques my code and can't approve its own findings. Same idea twice — don't
> trust output you haven't checked, including your own."

---

## If asked

- **"Did you run the subagents on this repo?"** — No. Built on Module 1, applied by hand
  here. `.claude/` is now in this repo and the next feature goes through it.
- **"Is the LLM required?"** — No. Deterministic planner backend, which is what makes the
  29-case evaluation reproducible in CI.
- **"What did you choose *not* to fix?"** — There's an eval result I deliberately left
  (`ai_interactions.md`, Task 4) and documented the reason instead of tuning to the metric.
