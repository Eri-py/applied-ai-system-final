"""Tests for src/why_not.py: title matching and the ordered cause analysis."""

import pytest

from src.agent import ENERGY_WINDOW, PlaylistResult
from src.recommender import load_songs, recommend_songs, score_song
from src.why_not import WhyNot, WhyNotOutcome, explain, find_song, why_not_outcome

PROFILE = {"genre": "lofi", "mood": "chill", "energy": 0.4}


@pytest.fixture(scope="module")
def songs():
    return load_songs()


def by_title(songs, title):
    return next(s for s in songs if s["title"] == title)


def make_result(songs, k=3, diversify=True, **overrides):
    picks = recommend_songs(PROFILE, songs, k=k, diversify=diversify)
    fields = dict(
        request="r",
        ok=True,
        picks=picks,
        profile=dict(PROFILE, _internal="x"),
        attempts=[{"iteration": 1, "picks": [s["title"] for s, _, _ in picks], "diversify": diversify}],
    )
    fields.update(overrides)
    return PlaylistResult(**fields)


# --- find_song --------------------------------------------------------------------------


def test_exact_match(songs):
    song, candidates = find_song("Gym Hero", songs)
    assert song["title"] == "Gym Hero" and candidates == []


def test_case_insensitive_and_stripped(songs):
    song, _ = find_song("  gYm hErO ", songs)
    assert song["title"] == "Gym Hero"


def test_unique_partial_match(songs):
    song, candidates = find_song("gym", songs)
    assert song["title"] == "Gym Hero" and candidates == []


def test_ambiguous_partial_match_lists_sorted_titles(songs):
    song, candidates = find_song("night", songs)
    assert song is None
    assert candidates == ["Midnight Coding", "Night Drive Loop"]


def test_no_match(songs):
    assert find_song("zzz not a song", songs) == (None, [])


def test_empty_query(songs):
    assert find_song("   ", songs) == (None, [])


def test_exact_title_wins_over_longer_substring_hits():
    songs = [
        {"id": 1, "title": "Rain"},
        {"id": 2, "title": "Rain Dance"},
    ]
    song, candidates = find_song("rain", songs)
    assert song["id"] == 1 and candidates == []


# --- explain ----------------------------------------------------------------------------


def test_on_playlist_reports_one_based_position(songs):
    result = make_result(songs)
    song = result.picks[1][0]
    out = explain(result, song, songs)
    assert out.position == 2 and out.cause is None and out.detail == ""
    assert out.score == score_song(PROFILE, song)[0]


def test_cold_start(songs):
    result = make_result(songs, cold_start=True)
    out = explain(result, by_title(songs, "Iron Lungs"), songs)
    assert out.cause == "cold_start"
    assert "no preferences" in out.detail and out.position is None


def test_energy_window(songs):
    song = by_title(songs, "Iron Lungs")
    result = make_result(songs, exclusions={int(song["id"]): "energy_outlier"})
    out = explain(result, song, songs)
    assert out.cause == "energy_window"
    low, high = 0.4 - ENERGY_WINDOW, 0.4 + ENERGY_WINDOW
    assert "0.98" in out.detail and f"{low:.2f}" in out.detail and f"{high:.2f}" in out.detail


def test_critic_repair_from_exclusion_code(songs):
    song = by_title(songs, "Iron Lungs")
    result = make_result(songs, exclusions={int(song["id"]): "zero_score"})
    out = explain(result, song, songs)
    assert out.cause == "critic_repair" and "zero_score" in out.detail


def test_critic_repair_from_earlier_attempt(songs):
    song = by_title(songs, "Iron Lungs")
    result = make_result(songs)
    result.attempts.insert(
        0,
        {"iteration": 1, "picks": ["Iron Lungs"], "diversify": True, "repairs": ["reorder_by_energy"]},
    )
    out = explain(result, song, songs)
    assert out.cause == "critic_repair"
    assert "reorder_by_energy" in out.detail and "attempt 1" in out.detail


def test_diversity_names_rule_and_artist(songs):
    result = make_result(songs, k=3, diversify=True)
    song = by_title(songs, "Focus Flow")  # top 3 undiversified, but LoRoom is already picked
    out = explain(result, song, songs)
    assert out.cause == "diversity"
    assert "artist" in out.detail and "LoRoom" in out.detail


def test_diversity_falls_back_to_genre_rule(songs):
    titles = ["Library Rain", "Spacewalk Thoughts", "Coffee Shop Stories"]
    picks = [(by_title(songs, t), 1.0, "") for t in titles]
    result = make_result(songs, picks=picks)
    out = explain(result, by_title(songs, "Midnight Coding"), songs)  # no LoRoom pick
    assert out.cause == "diversity"
    assert "genre" in out.detail and "lofi" in out.detail


def test_unrepresented_artist_and_genre_is_not_diversity(songs):
    song = by_title(songs, "Midnight Coding")
    others = [s for s in songs if s["genre"] != song["genre"] and s["artist"] != song["artist"]]
    result = make_result(songs, picks=[(s, 1.0, "") for s in others[:3]])
    out = explain(result, song, songs)
    assert out.cause == "lower_score"


def test_diversified_song_outside_raw_top_k_but_above_lowest_pick_is_diversity(songs):
    song = by_title(songs, "Night Drive Loop")  # Neon Echo, 0.45
    titles = ["Sunrise City", "Gym Hero", "Iron Lungs"]  # Neon Echo already picked at 0.24
    result = make_result(songs, k=3, diversify=True, picks=[(by_title(songs, t), 1.0, "") for t in titles])
    top = recommend_songs(PROFILE, songs, k=3, diversify=False)
    needed = min(score_song(PROFILE, p)[0] for p, _, _ in result.picks)
    assert song["id"] not in [s["id"] for s, _, _ in top]  # not the in-top-k path
    assert score_song(PROFILE, song)[0] > needed
    out = explain(result, song, songs)
    assert out.cause == "diversity"
    assert "artist" in out.detail and "Neon Echo" in out.detail


def test_lower_score_states_needed_score(songs):
    result = make_result(songs, k=3, diversify=False)
    song = by_title(songs, "Iron Lungs")
    needed = min(score_song(PROFILE, p)[0] for p, _, _ in result.picks)
    out = explain(result, song, songs)
    assert out.cause == "lower_score"
    assert f"{out.score:.2f}" in out.detail and f"{needed:.2f}" in out.detail


def test_lower_score_without_picks(songs):
    result = make_result(songs, picks=[], attempts=[])
    out = explain(result, by_title(songs, "Iron Lungs"), songs)
    assert out.cause == "lower_score" and "no song qualified" in out.detail


def test_explain_is_deterministic(songs):
    result = make_result(songs)
    song = by_title(songs, "Focus Flow")
    first, second = explain(result, song, songs), explain(result, song, songs)
    assert isinstance(first, WhyNot) and first == second


# --- why_not_outcome --------------------------------------------------------------------


def test_outcome_explains_unique_title(songs):
    result = make_result(songs)
    outcome = why_not_outcome("Focus Flow", result, songs)
    assert outcome.query == "Focus Flow" and outcome.candidates == []
    assert outcome.explained == explain(result, by_title(songs, "Focus Flow"), songs)


def test_outcome_lists_sorted_candidates_when_ambiguous(songs):
    outcome = why_not_outcome("night", make_result(songs), songs)
    assert outcome.explained is None
    assert len(outcome.candidates) > 1 and outcome.candidates == sorted(outcome.candidates)


def test_outcome_is_empty_for_unknown_title(songs):
    outcome = why_not_outcome("zzz no such song", make_result(songs), songs)
    assert outcome == WhyNotOutcome(query="zzz no such song")
