"""Questions answered through converse (asking.py): the answer reaches the
question that waits for it, an old answer is never handed to the next
question, and stop ends a waiting question at once. Before this the skill
used get_response(), whose second thread kept an old answer and missed
"stop" where there are no real threads (Emkay in a browser)."""
import threading
import time
from unittest.mock import MagicMock

from ovos_bus_client.message import Message
from ovos_bus_client.session import Session


def _said(utterance, sid="s1"):
    return Message("x.converse.request", {"utterances": [utterance], "lang": "en-US"},
                   {"session": Session(sid).serialize()})


def _ask_in_thread(skill, sid="s1"):
    out = {}
    skill.speak_dialog = MagicMock()
    msg = Message("x", {}, {"session": Session(sid).serialize()})
    thread = threading.Thread(target=lambda: out.setdefault("answer", skill.listen_for_answer(
        dialog="q", data={}, num_retries=0, message=msg)), daemon=True)
    thread.start()
    for _ in range(100):  # until the question listens
        if skill.can_converse(_said("")):
            break
        time.sleep(0.01)
    return thread, out


def test_the_answer_reaches_the_question(skill):
    thread, out = _ask_in_thread(skill)
    assert skill.converse(_said("c")) is True
    thread.join(2)
    assert out["answer"] == "c"


def test_an_old_answer_is_not_given_to_the_next_question(skill):
    thread, out = _ask_in_thread(skill)
    skill.converse(_said("c"))
    thread.join(2)
    assert not skill.can_converse(_said("c"))     # between questions nothing is taken
    assert skill.converse(_said("c")) is False
    thread, out = _ask_in_thread(skill)
    assert thread.is_alive()                        # waits for a new answer
    skill.converse(_said("a"))
    thread.join(2)
    assert out["answer"] == "a"


def test_another_session_is_not_taken(skill):
    thread, out = _ask_in_thread(skill, "s1")
    assert not skill.can_converse(_said("c", "s2"))
    assert skill.converse(_said("c", "s2")) is False
    skill.converse(_said("b", "s1"))
    thread.join(2)
    assert out["answer"] == "b"


def test_wake_ends_a_waiting_question(skill):
    thread, out = _ask_in_thread(skill)
    skill.wake("s1")
    thread.join(2)
    assert not thread.is_alive() and out["answer"] is None


def test_stop_session_wakes_the_question(skill):
    state = skill._stop_state()
    state["active"].add("s1")
    thread, out = _ask_in_thread(skill)
    assert skill.stop_session(Session("s1")) is True
    thread.join(2)
    assert not thread.is_alive() and out["answer"] is None
    assert "s1" in state["requested"]
