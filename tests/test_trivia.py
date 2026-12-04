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
"""The questions and picking a round, in trivia.py."""
import random

import pytest

from ovos_skill_trivia_quiz import trivia as T


def test_own_questions_are_complete_in_every_language():
    for q in T._OWN:
        assert q["category"] in T.CATEGORIES, q["id"]
        assert set(q["question"]) == set(T.LANGS), q["id"]
        for lang in T.LANGS:
            opts = q["options"][lang]
            assert len(opts) == 3 and len({T.normalize(o) for o in opts}) == 3, (q["id"], lang)
            assert q["question"][lang].strip(), (q["id"], lang)


def test_own_question_ids_are_unique():
    ids = [q["id"] for q in T._OWN]
    assert len(ids) == len(set(ids))


def test_every_category_has_questions_in_every_language():
    for lang in T.LANGS:
        for cat in T.CATEGORIES:
            assert T.own_questions(lang, cat) or T.wikidata_questions(lang, cat), (lang, cat)


def test_wikidata_kinds_have_enough_questions():
    for kind, k in T.KINDS.items():
        assert k["category"] in T.CATEGORIES
        assert len(k["questions"]) >= 15, kind
        assert len({q["subject"] for q in k["questions"]}) == len(k["questions"]), kind


@pytest.mark.parametrize("lang", ["en-US", "da-DK", "eu-ES", "pt-BR"])
def test_a_wikidata_question_has_three_different_options_and_the_right_one(lang):
    random.seed(1)
    for kind, subject, answer in T.wikidata_questions(lang):
        q = T.make_wikidata_question(kind, subject, answer, lang)
        assert len(set(q["options"])) == 3
        assert q["options"][q["correct"]] == T.NAMES[answer][lang]
        assert q["subject"] == T.NAMES[subject][lang]


def test_own_question_options_are_shuffled_but_the_right_one_is_kept():
    random.seed(2)
    q = next(x for x in T._OWN if x["id"] == "spider_legs")
    seen = set()
    for _ in range(30):
        made = T.make_own_question(q, "en-us")
        assert made["options"][made["correct"]] == "8"
        seen.add(made["correct"])
    assert seen == {0, 1, 2}


def test_a_round_has_the_asked_length_no_repeats_and_a_mix():
    random.seed(3)
    for lang in T.LANGS:
        r = T.pick_round(lang, 10)
        assert len(r) == 10
        assert len({q["id"] for q in r}) == 10
        assert any(q["kind"] == "own" for q in r) and any(q["kind"] != "own" for q in r)
        assert len({q["kind"] for q in r if q["kind"] != "own"}) >= 3


def test_a_category_round():
    random.seed(4)
    r = T.pick_round("en-us", 10, "art")
    assert r and all(q["category"] == "art" for q in r)
    r = T.pick_round("en-us", 10, "emkay")
    assert len(r) == len(T.own_questions("en-us", "emkay"))


def test_recent_questions_are_avoided_while_there_are_others():
    random.seed(5)
    first = T.pick_round("en-us", 10)
    second = T.pick_round("en-us", 10, avoid=[q["id"] for q in first])
    assert not {q["id"] for q in first} & {q["id"] for q in second}


@pytest.mark.parametrize("said,options,expected", [
    ("it's vincent van gogh", ["Claude Monet", "Vincent van Gogh", "Rembrandt"], 1),
    ("van gogh", ["Claude Monet", "Vincent van Gogh", "Rembrandt"], 1),
    ("monet", ["Claude Monet", "Vincent van Gogh", "Rembrandt"], 0),
    ("8", ["6", "8", "10"], 1),
    ("the bat", ["the bat", "the flying squirrel", "the penguin"], 0),
    ("grimm", ["Hans Christian Andersen", "the Brothers Grimm", "Aesop"], 1),
    ("no idea", ["Hans Christian Andersen", "the Brothers Grimm", "Aesop"], None),
    ("", ["a", "b", "c"], None),
    ("brødrene grim", ["H.C. Andersen", "Brødrene Grimm", "Æsop"], 1),
])
def test_picked_option(said, options, expected):
    assert T.picked_option(said, options) == expected
