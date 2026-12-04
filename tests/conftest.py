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
"""Shared pytest fixtures for the trivia-quiz skill test suite."""
import base64
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# the package is installed (pip install -e .), so its own modules import as
# they do on a device
import ovos_skill_trivia_quiz as skill_module
from ovos_skill_trivia_quiz import screen as screen_mod

TriviaQuiz = skill_module.TriviaQuiz


def make_skill(monkeypatch, lang="en-us", settings=None):
    s = TriviaQuiz.__new__(TriviaQuiz)
    s.log = MagicMock()
    s.skill_id = "ovos-skill-trivia-quiz.test"
    s.status = MagicMock()
    s._bus = MagicMock()
    monkeypatch.setattr(TriviaQuiz, "lang", lang, raising=False)
    monkeypatch.setattr(TriviaQuiz, "settings", settings if settings is not None else {}, raising=False)
    s.res_dir = str(Path(__file__).resolve().parents[1])
    s._lang_resources = {}
    s._voc_cache = {}
    monkeypatch.setattr(TriviaQuiz, "_auto_register_entity_files", lambda *a, **k: None, raising=False)
    s._recent = []
    s.speak_dialog = MagicMock()
    s.speak = MagicMock()
    return s


@pytest.fixture
def skill(monkeypatch):
    return make_skill(monkeypatch)


@pytest.fixture
def danish(monkeypatch):
    return make_skill(monkeypatch, "da-dk")


@pytest.fixture
def gui(skill, monkeypatch):
    gui = MagicMock()
    gui.connected = True
    monkeypatch.setattr(TriviaQuiz, "gui", gui, raising=False)
    monkeypatch.setattr(screen_mod, "RELEASE_AFTER", 0)

    def pictures():
        out = []
        for c in gui.__setitem__.call_args_list:
            if c.args[0] == "image":
                picture = base64.b64decode(c.args[1].split(",", 1)[1]).decode()
                ET.fromstring(picture)
                out.append(picture)
        return out
    gui.pictures = pictures
    return gui


def said(skill):
    return [c[0][0] for c in skill.speak_dialog.call_args_list]


def msg(**data):
    m = MagicMock()
    m.data = data
    return m
