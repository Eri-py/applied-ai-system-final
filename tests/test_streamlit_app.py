"""Tests for streamlit_app.py via Streamlit's AppTest, always offline and without run logs."""

import json
import os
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
    # load_dotenv would write .env's real key into os.environ, past monkeypatch's reach
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)


def test_app_run_does_not_leak_api_key_into_environ(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    AppTest.from_file(APP, default_timeout=30).run()
    assert "ANTHROPIC_API_KEY" not in os.environ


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
    for i, (row, song) in enumerate(zip(rows, expected), start=1):
        assert f"**{i}. {song['title']}**" in row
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


def _run_why_not(query: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].set_value(REQUEST)
    at.text_input[1].set_value(query).run()
    at.button[0].click().run()
    assert not at.exception
    return at


def _expander(at: AppTest, prefix: str):
    return [e for e in at.expander if e.label.startswith(prefix)]


def test_detail_expanders_exist_without_why_not():
    at = _run(REQUEST)
    labels = [e.label for e in at.expander]
    for name in ["Retrieved notes", "Derived profile", "Agent loop", "Confidence breakdown", "Summary"]:
        assert name in labels
    assert not _expander(at, "Why not")


def test_why_not_for_a_song_off_the_playlist():
    at = _run_why_not("gym")
    (box,) = _expander(at, "Why not")
    assert "Not on the playlist" in "\n".join(m.value for m in box.markdown)


def test_why_not_lists_ambiguous_candidates():
    at = _run_why_not("night")
    (box,) = _expander(at, "Why not")
    text = "\n".join(m.value for m in box.markdown)
    assert "Midnight Coding" in text and "Night Drive Loop" in text


def test_why_not_unknown_title_is_not_in_catalog():
    at = _run_why_not("zzzz nonexistent")
    (box,) = _expander(at, "Why not")
    assert "not in the catalog" in "\n".join(m.value for m in box.markdown)


def test_why_not_query_stays_with_its_run():
    at = _run_why_not("gym")
    at.text_input[1].set_value("night").run()
    assert _expander(at, "Why not")[0].label == 'Why not "gym"?'


def test_mode_shows_in_derived_profile():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.selectbox[1].select("energy_focused")
    at.text_input[0].set_value(REQUEST).run()
    at.button[0].click().run()
    assert not at.exception
    (box,) = _expander(at, "Derived profile")
    assert "energy_focused" in "\n".join(m.value for m in box.markdown)


def test_offline_toggle_forces_offline(monkeypatch):
    monkeypatch.delenv("VIBEFINDER_OFFLINE")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.toggle[0].set_value(True)
    at.text_input[0].set_value(REQUEST).run()
    at.button[0].click().run()
    assert not at.exception
    assert at.caption[0].value.startswith("Planner: offline (deterministic planner; forced)")


def test_run_flag_is_set_while_the_agent_runs_and_cleared_after(monkeypatch):
    import streamlit as st

    seen = {}

    def stub(self, request, overrides=None):
        seen["running"] = st.session_state["running"]
        seen["calls"] = seen.get("calls", 0) + 1
        return real(self, request, overrides=overrides)

    real = agent_module.VibeAgent.run
    monkeypatch.setattr(agent_module.VibeAgent, "run", stub)
    at = _run(REQUEST)
    assert seen == {"running": True, "calls": 1}
    assert at.session_state["running"] is False
    assert not at.button[0].disabled
    assert at.subheader[0].value.startswith("Playlist")


def test_failing_run_unlocks_the_ui_and_reports_the_error(monkeypatch):
    def boom(self, request, overrides=None):
        raise RuntimeError("backend down")

    monkeypatch.setattr(agent_module.VibeAgent, "run", boom)
    at = _run(REQUEST)
    assert at.session_state["running"] is False
    assert not at.button[0].disabled and not at.text_input[0].disabled
    assert "backend down" in at.error[0].value


def test_degraded_run_shows_the_fallback_notice_with_its_reason(monkeypatch):
    real = agent_module.VibeAgent.run

    def degraded(self, request, overrides=None):
        result = real(self, request, overrides=overrides)
        result.degraded = True
        result.degrade_reason = "stub reason: model timed out"
        return result

    monkeypatch.setattr(agent_module.VibeAgent, "run", degraded)
    at = _run(REQUEST)
    assert "The model call failed, so the offline planner was used." in at.info[0].value
    assert "stub reason: model timed out" in at.info[0].value


def test_normal_run_shows_no_info_notice():
    at = _run(REQUEST)
    assert not at.info


def test_refusal_without_a_guardrail_code_omits_the_suffix(monkeypatch):
    real = agent_module.VibeAgent.run

    def codeless(self, request, overrides=None):
        result = real(self, request, overrides=overrides)
        result.guardrail.code = ""
        return result

    monkeypatch.setattr(agent_module.VibeAgent, "run", codeless)
    at = _run("how do I fix my carburettor")
    assert at.error
    assert "guardrail" not in at.error[0].value


def test_summary_and_confidence_expanders_are_skipped_when_empty(monkeypatch):
    real = agent_module.VibeAgent.run

    def blank(self, request, overrides=None):
        result = real(self, request, overrides=overrides)
        result.summary = ""
        result.confidence = None
        return result

    monkeypatch.setattr(agent_module.VibeAgent, "run", blank)
    at = _run(REQUEST)
    assert not _expander(at, "Summary")
    assert not _expander(at, "Confidence breakdown")
