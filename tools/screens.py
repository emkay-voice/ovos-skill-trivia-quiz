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

"""Writes docs/screens.svg: what a round looks like on a screen, for the
README. Needs the skill installed (pip install -e .).

    python tools/screens.py
"""
from pathlib import Path

from ovos_skill_trivia_quiz import question_picture
from ovos_skill_trivia_quiz import screen as S

ROOT = Path(__file__).resolve().parents[1]


def screens():
    painters = ["Claude Monet", "Vincent van Gogh", "Rembrandt"]
    q = "Who painted The Starry Night?"
    spider = ["6", "8", "10"]
    emkay = ["Mycroft's Mark 1 and Mark II", "a robot in a cartoon", "a kind of mushroom"]
    return [
        S.progress([True, True], 10) + question_picture(q, "art", "art", painters),
        S.progress([True, True, True], 10) + question_picture(q, "art", "art", painters, 1, 1) + S.verdict(True),
        S.progress([True, True, True, False], 10) + question_picture(
            "How many legs does a spider have?", "nature", "nature", spider, 0, 1) + S.verdict(False),
        S.progress([True, True, True, False, True], 10) + question_picture(
            "Where does Emkay's name come from?", "Emkay", "emkay", emkay),
        S.score(9, 10),
    ]


def main():
    size, gap = 260, 16
    bodies = screens()
    cells = "".join(
        f'<svg x="{i * (size + gap)}" y="0" width="{size}" height="{size}" viewBox="0 0 400 400">'
        f'<rect width="400" height="400" rx="28" fill="#000" stroke="#333" stroke-width="4"/>{b}</svg>'
        for i, b in enumerate(bodies))
    width = len(bodies) * (size + gap) - gap
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'viewBox="0 0 {width} {size}" fill="none" '
           f'stroke-linecap="round" stroke-linejoin="round">{cells}</svg>\n')
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "screens.svg").write_text(out, encoding="utf-8")
    print("docs/screens.svg:", len(bodies), "screens,", len(out) // 1024, "kB")


if __name__ == "__main__":
    main()
