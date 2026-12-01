"""Tests for streamlit_app.py via Streamlit's AppTest, always offline and without run logs."""

import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import agent as agent_module
from src.app import main

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")

REQUEST = "something gentle for a rainy sunday morning"


@pytest.fixture(autouse=True)
def offline_env(monkeypatch):
    monkeypatch.setenv("VIBEFINDER_OFFLINE", "1")
    monkeypatch.setenv("VIBEFINDER_NO_LOG", "1")


def _run(request: str, songs=None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    if songs is not None:
        at.selectbox[0].select(songs)
    at.text_input[0].set_value(request).run()
    at.button[0].click().run()
    assert not at.exception
    return at


def _texts(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_first_load_disables_button_and_shows_empty_state():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert at.button[0].label == "Find songs" and at.button[0].disabled
    assert "No playlist yet" in [s.value for s in at.subheader]


def test_playlist_matches_the_cli(capsys):
    main([REQUEST, "--json"])
    expected = json.loads(capsys.readouterr().out)["playlist"]
    at = _run(REQUEST)
    assert "Planner:" in at.caption[0].value
    rows = [m.value for m in at.markdown if re.match(r"\*\*\d+\. ", m.value)]
    assert len(rows) == len(expected)
    for row, song in zip(rows, expected):
        assert f"**{rows.index(row) + 1}. {song['title']}**" in row
        assert f"score {song['score']:.2f}" in row


def test_reasons_show_their_weights():
    at = _run(REQUEST)
    assert re.search(r"\(\+\d+\.\d\d\)", _texts(at))


def test_songs_setting_limits_the_playlist():
    at = _run(REQUEST, songs=3)
    rows = [m.value for m in at.markdown if re.match(r"\*\*\d+\. ", m.value)]
    assert len(rows) == 3


def test_off_domain_request_is_refused():
    at = _run("how do I fix my carburettor")
    assert "off_domain" in at.error[0].value
    assert not [m for m in at.markdown if re.match(r"\*\*\d+\. ", m.value)]
    assert "Playlist" not in [s.value for s in at.subheader]


def test_unresolved_failure_shows_a_warning(monkeypatch):
    real = agent_module.check_playlist

    def failing(picks, profile, state):
        verdict = real(picks, profile, state)
        verdict.failures.append(agent_module.Failure(code="stub_code", detail="stub detail"))
        return verdict

    monkeypatch.setattr(agent_module, "check_playlist", failing)
    at = _run(REQUEST)
    assert "doesn't fully meet your request" in at.warning[0].value
    assert "[stub_code] stub detail" in at.warning[0].value
