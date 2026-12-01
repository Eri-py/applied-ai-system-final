"""Explains why one named catalog song is, or is not, on a finished playlist.

Pure and deterministic: it reads the `PlaylistResult` the agent already produced and
re-scores with the same functions the pipeline used. No randomness, no model calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.agent import ENERGY_WINDOW, PlaylistResult
from src.recommender import recommend_songs, score_song


@dataclass
class WhyNot:
    """One song's score breakdown plus a single stated cause for its absence."""

    song: Dict
    score: float
    reasons: List[str] = field(default_factory=list)
    position: Optional[int] = None
    cause: Optional[str] = None
    detail: str = ""


@dataclass
class WhyNotOutcome:
    """What a why-not lookup found: an explanation, several candidates, or neither (not found)."""

    query: str
    explained: Optional[WhyNot] = None
    candidates: List[str] = field(default_factory=list)


def find_song(query: str, songs: List[Dict]) -> Tuple[Optional[Dict], List[str]]:
    """Returns (song, []) on a unique match, (None, sorted titles) when ambiguous."""
    needle = query.strip().lower()
    if not needle:
        return None, []
    for song in songs:
        if song["title"].lower() == needle:
            return song, []
    hits = [song for song in songs if needle in song["title"].lower()]
    if len(hits) == 1:
        return hits[0], []
    return None, sorted(song["title"] for song in hits)


def explain(result: PlaylistResult, song: Dict, songs: List[Dict]) -> WhyNot:
    """Applies the ordered cause checks and reports the first that holds."""
    prefs = {k: v for k, v in result.profile.items() if not k.startswith("_")}
    mode = prefs.get("mode")
    score, reasons = score_song(prefs, song, mode=mode)
    out = WhyNot(song=song, score=score, reasons=reasons)
    song_id = int(song["id"])
    title = song["title"]

    for index, (pick, _, _) in enumerate(result.picks, start=1):
        if int(pick["id"]) == song_id:
            out.position = index
            return out

    if result.cold_start:
        out.cause = "cold_start"
        out.detail = (
            "the request set no preferences, so the playlist was sampled for coverage, not ranked."
        )
        return out

    code = result.exclusions.get(song_id)
    if code == "energy_outlier":
        target = float(prefs.get("energy", 0.0))
        out.cause = "energy_window"
        out.detail = (
            f"its energy {float(song['energy']):.2f} is outside the allowed window "
            f"{target - ENERGY_WINDOW:.2f} to {target + ENERGY_WINDOW:.2f} around the target "
            f"energy {target:.2f}, so the critic excluded it."
        )
        return out
    if code is not None:
        out.cause = "critic_repair"
        out.detail = f"the critic excluded it for failing the {code or 'unknown'} check."
        return out

    final = len(result.attempts) - 1
    for index in range(final - 1, -1, -1):
        attempt = result.attempts[index]
        if title in attempt.get("picks", []):
            repairs = attempt.get("repairs") or []
            out.cause = "critic_repair"
            out.detail = (
                f"it was picked on attempt {attempt.get('iteration', index + 1)} but dropped "
                f"after the repair {', '.join(repairs) if repairs else 'step'}."
            )
            return out

    k = len(result.picks)
    # Lowest raw pick score: a song above it only lost because the diversity penalty reordered picks.
    needed = min((score_song(prefs, p, mode=mode)[0] for p, _, _ in result.picks), default=None)
    if result.attempts and result.attempts[-1].get("diversify") and k:
        pool = [s for s in songs if int(s["id"]) not in result.exclusions]
        top = recommend_songs(prefs, pool, k=k, mode=mode, diversify=False)
        artist_on = any(p["artist"].lower() == song["artist"].lower() for p, _, _ in result.picks)
        genre_on = any(p["genre"].lower() == song["genre"].lower() for p, _, _ in result.picks)
        in_top = any(int(s["id"]) == song_id for s, _, _ in top)
        # Only blame diversity when the named artist or genre is really on the playlist.
        if (artist_on or genre_on) and (in_top or score > needed):
            rule, name = ("artist", song["artist"]) if artist_on else ("genre", song["genre"])
            out.cause = "diversity"
            out.detail = (
                f"it scored high enough, but the diversity rule ({rule}) kept it out because "
                f"{name} was already represented on the playlist."
            )
            return out

    out.cause = "lower_score"
    if not result.picks:
        out.detail = "no song qualified for the playlist."
    else:
        out.detail = (
            f"its score {score:.2f} is below {needed:.2f}, the lowest score on the playlist, "
            "which it needed to place."
        )
    return out


def why_not_outcome(query: str, result: PlaylistResult, songs: List[Dict]) -> WhyNotOutcome:
    """Finds the named song, then explains it when exactly one catalog song matches."""
    song, candidates = find_song(query, songs)
    if song is None:
        return WhyNotOutcome(query=query, candidates=candidates)
    return WhyNotOutcome(query=query, explained=explain(result, song, songs))
