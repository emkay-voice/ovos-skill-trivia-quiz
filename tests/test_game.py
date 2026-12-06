# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""A round: asking, grading by letter or by the answer, the score."""
from unittest.mock import MagicMock, patch

import pytest

from ovos_skill_trivia_quiz import trivia as T
from conftest import make_skill, msg, said

Q1 = {"id": "own:spider_legs", "category": "nature", "kind": "own", "text": "How many legs does a spider have?",
      "options": ["6", "8", "10"], "correct": 1}
Q2 = {"id": "painting:Q12418", "category": "art", "kind": "painting", "subject": "Mona Lisa",
      "options": ["Leonardo da Vinci", "Claude Monet", "Rembrandt"], "correct": 0}
Q3 = {"id": "capital:Q90", "category": "geography", "kind": "capital", "subject": "Paris",
      "options": ["Germany", "Italy", "France"], "correct": 2}


def play(skill, questions, *answers, category=None):
    skill.listen_for_answer = MagicMock(side_effect=list(answers))
    with patch.object(T, "pick_round", return_value=questions) as pick:
        if category:
            skill.handle_play_category(msg(category=category, utterance=f"{category} trivia"))
        else:
            skill.handle_play(msg())
    return pick


def asked(skill):
    return [c[1]["data"] for c in skill.listen_for_answer.call_args_list]


def test_a_round(skill):
    play(skill, [Q1, Q2, Q3], "b", "leonardo", "germany")
    data = asked(skill)
    assert data[0] == {"question": "How many legs does a spider have?", "choice_a": "6", "choice_b": "8", "choice_c": "10"}
    assert data[1]["question"] == "Who painted Mona Lisa?"
    assert data[2]["question"] == "Paris is the capital of which country?"
    assert said(skill)[0] == "start"
    assert skill.speak_dialog.call_args_list[0][0][1] == {"count": 3}
    end = skill.speak_dialog.call_args_list[-1][0]
    assert end == ("finished_good", {"correct": 2, "total": 3})
    assert ("trivia_wrong", {"letter": "C", "answer": "France"}) in [c[0][:2] for c in skill.speak_dialog.call_args_list]


def test_perfect_and_poor_rounds(skill):
    play(skill, [Q1, Q3], "eight", "c")
    assert skill.speak_dialog.call_args_list[-1][0][0] == "finished_perfect"
    skill.speak_dialog.reset_mock()
    play(skill, [Q1, Q3], "a", "a")
    assert skill.speak_dialog.call_args_list[-1][0][0] == "finished_ok"


def test_a_letter_inside_a_long_answer_is_not_a_letter(skill):
    play(skill, [Q1], "I have a feeling it is many")
    assert skill.speak_dialog.call_args_list[-1][0] == ("finished_ok", {"correct": 0, "total": 1})


def test_category_round(skill):
    pick = play(skill, [Q2], "a", category="art")
    assert pick.call_args[0][2] == "art"
    assert said(skill)[0] == "start_category"
    assert skill.speak_dialog.call_args_list[0][0][1]["category"] == "art"


def test_unknown_category(skill):
    skill.listen_for_answer = MagicMock()
    skill.handle_play_category(msg(category="cheese", utterance="cheese trivia"))
    assert said(skill) == ["category_not_understood"]
    data = skill.speak_dialog.call_args[0][1]
    assert data["categories"].endswith("or Emkay")
    skill.listen_for_answer.assert_not_called()


def test_danish_round(danish):
    q = dict(Q2, subject="Mona Lisa", options=["Leonardo da Vinci", "Claude Monet", "Rembrandt"])
    play(danish, [q], "leonardo da vinci")
    assert asked(danish)[0]["question"] == "Hvem malede Mona Lisa?"
    assert danish.speak_dialog.call_args_list[-1][0] == ("finished_perfect", {"correct": 1, "total": 1})


def test_danish_category(danish):
    pick = play(danish, [Q2], "a", category="kunst")
    assert pick.call_args[0][2] == "art"


def test_round_length_from_settings(monkeypatch):
    s = make_skill(monkeypatch, settings={"questions_per_round": 5})
    s.listen_for_answer = MagicMock(return_value="a")
    s.handle_play(msg())
    assert s.listen_for_answer.call_count == 5
    s = make_skill(monkeypatch, settings={"questions_per_round": "lots"})
    assert s._round_length() == 10


def test_questions_are_remembered_between_rounds(skill):
    skill.listen_for_answer = MagicMock(return_value="a")
    skill.handle_play(msg())
    first = list(skill._recent)
    assert len(first) == 10
    skill.handle_play(msg())
    assert not set(first) & set(skill._recent[-10:])


def test_no_answer_ends_the_round(skill):
    play(skill, [Q1, Q2], None)
    assert skill.listen_for_answer.call_count == 1
    assert "quiz_no_answer" in said(skill)
    assert not any(d.startswith("finished") for d in said(skill))


def test_stop(skill):
    from ovos_bus_client.message import Message
    from ovos_bus_client.session import Session
    m = Message("test", {}, {"session": Session("s1").serialize()})

    def answer(*a, **k):
        assert skill.can_stop(m)
        skill.stop_session(Session("s1"))
        return None
    skill.listen_for_answer = MagicMock(side_effect=answer)
    with patch.object(T, "pick_round", return_value=[Q1, Q2]):
        skill.handle_play(m)
    assert skill.listen_for_answer.call_count == 1
    assert "quiz_no_answer" not in said(skill)
    assert not skill.can_stop(m)


def test_every_question_kind_has_its_words(skill):
    for kind in T.KINDS:
        text = skill._question_text({"kind": kind, "subject": "X"})
        assert "X" in text and "{" not in text


def test_screen_shows_question_options_and_answer(skill, gui):
    play(skill, [Q2], "b")
    pics = gui.pictures()
    assert len(pics) == 3
    assert "Who painted Mona Lisa?" in pics[0] and "Rembrandt" in pics[0]
    assert "#123322" in pics[1] and "#3a1616" in pics[1]   # right green, picked red
