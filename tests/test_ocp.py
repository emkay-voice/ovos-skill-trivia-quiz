"""OCP: "play trivia" reaches OCP's pipeline before the play intents, so the
quiz must answer OCP's search as a game."""
import threading
import time

from ovos_bus_client.message import Message
from ovos_utils.ocp import MediaType, PlaybackType

from conftest import make_skill


def test_search_finds_the_quiz(skill):
    found = skill.search_trivia("trivia", MediaType.GAME)
    assert len(found) == 1
    entry = found[0]
    assert entry.uri == "trivia:"
    assert entry.match_confidence == 100
    assert entry.playback == PlaybackType.SKILL
    assert entry.media_type == MediaType.GAME


def test_search_with_a_category(skill):
    found = skill.search_trivia("a music trivia quiz", MediaType.GENERIC)
    assert found[0].uri == "trivia:music"


def test_music_search_ranks_lower(skill):
    assert skill.search_trivia("trivia", MediaType.MUSIC)[0].match_confidence == 80


def test_other_media_is_not_ours(skill):
    assert skill.search_trivia("the beatles", MediaType.MUSIC) == []


def test_danish_search(monkeypatch):
    s = make_skill(monkeypatch, "da-dk")
    assert s.search_trivia("quiz", MediaType.GAME)
    assert s.search_trivia("quizspillet", MediaType.GENERIC)


def test_every_language_has_ocp_words():
    from pathlib import Path

    from test_locale import LANGS
    root = Path(__file__).resolve().parents[1] / "locale"
    for lang in (root / name for name in LANGS):
        assert (lang / "trivia_skill.voc").read_text().strip(), lang.name


def test_ocp_play_runs_a_round_and_stops_ocp(skill):
    played = []
    done = threading.Event()

    def play(category=None):
        played.append(category)
    skill._play = play
    skill._playing = threading.Event()
    skill._playing.set()
    orig = skill._ocp_stopped

    def stopped():
        orig()
        done.set()
    skill._ocp_stopped = stopped
    skill._ocp_play(Message("x", {"uri": "trivia:music"}))
    assert done.wait(5)
    assert played == ["music"]
    states = [c.args[0].data.get("state") for c in skill.bus.emit.call_args_list
              if c.args[0].msg_type == "ovos.common_play.player.state"]
    assert states == [0]  # PlayerState.STOPPED
    assert not skill._playing.is_set()


def test_ocp_stop_ends_the_round(skill):
    state = skill._stop_state()
    state["active"].add("default")
    skill.stop()
    assert "default" in state["requested"]
