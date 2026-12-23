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

"""Every language has every text, with the same {fields} (design guide:
languages.md), and no intent line has two slots next to each other
(ovos-workshop 9.x rejects those)."""
import json
import re
from pathlib import Path

import pytest

LOCALE = Path(__file__).resolve().parents[1] / "locale"
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
EN = LOCALE / "en-US"


def fields(path):
    return {f for line in path.read_text(encoding="utf-8").splitlines() for f in re.findall(r"\{(\w+)\}", line)}


@pytest.mark.parametrize("lang", LANGS)
def test_same_files_and_fields_as_english(lang):
    d = LOCALE / lang
    assert sorted(p.name for p in d.iterdir()) == sorted(p.name for p in EN.iterdir())
    for en_file in EN.iterdir():
        if en_file.suffix in (".dialog", ".intent"):
            other = d / en_file.name
            assert other.read_text(encoding="utf-8").strip(), f"{lang}/{en_file.name} is empty"
            if en_file.suffix == ".dialog":
                assert fields(other) == fields(en_file), f"{lang}/{en_file.name}"
            else:
                # an intent may have lines without its slot, but no other slot
                assert fields(other) <= fields(en_file), f"{lang}/{en_file.name}"


@pytest.mark.parametrize("lang", LANGS)
def test_every_dialog_line_has_all_its_fields(lang):
    for f in (LOCALE / lang).glob("*.dialog"):
        lines = f.read_text(encoding="utf-8").splitlines()
        want = fields(EN / f.name)
        for line in lines:
            assert set(re.findall(r"\{(\w+)\}", line)) == want, f"{lang}/{f.name}: {line!r}"


@pytest.mark.parametrize("path", sorted(LOCALE.glob("*/*.intent")), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_no_intent_line_has_two_slots_next_to_each_other(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        assert not re.search(r"\}\s*\{", line), line


@pytest.mark.parametrize("lang", LANGS)
def test_skill_json(lang):
    meta = json.loads((LOCALE / lang / "skill.json").read_text(encoding="utf-8"))
    assert meta["skill_id"] == "ovos-skill-trivia-quiz.emkay-voice"
    assert meta["license"] == "Apache-2.0" and meta["author"] == "emkay-voice"
    assert meta["name"] and meta["description"] and len(meta["examples"]) >= 5
    assert "emkay" in meta["tags"]
