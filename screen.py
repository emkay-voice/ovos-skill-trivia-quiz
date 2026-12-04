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

"""The quiz on the screen - the same file in every *-practice skill
(geography, geometry, math), so a quiz looks and behaves the same in all of
them. Change it in one, copy it to the others.

A quiz is still a voice quiz: the screen only shows what is said, so it can
be seen too - the question's picture, how far the quiz has come (a dot per
question, green or red once answered), the answer once given, and the score
at the end. Without a screen, or with the skill's `show_pictures` setting
off, nothing here does anything.

Every picture is an SVG made on the spot (white on a dark screen, like the
rest of Emkay) and shown through OVOS' own image page, SYSTEM_ImageFrame, so
it works on any OVOS screen: Emkay, a Mark II, the Qt GUI.
"""
import base64
import json
import threading
from pathlib import Path

WHITE, GREY, DIM, BLUE = "#fff", "#6f6f6f", "#2a2a2a", "#22a7f0"
GREEN, RED = "#7ee0a0", "#ff6b6b"
FONT = "system-ui,sans-serif"
W = H = 400
RELEASE_AFTER = 8  # seconds the score stays up after the quiz


def svg(body, w=W, h=H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 {w} {h}" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round">'
            f'<rect width="{w}" height="{h}" fill="#000"/>{body}</svg>\n')


def data_uri(picture):
    return "data:image/svg+xml;base64," + base64.b64encode(picture.encode("utf-8")).decode("ascii")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def text(x, y, s, size=24, fill=WHITE, anchor="middle", weight="normal"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" '
            f'font-family="{FONT}" font-weight="{weight}" text-anchor="{anchor}">{esc(s)}</text>')


def wrap(s, chars):
    """Words into lines of at most `chars` characters (a no-break space, as
    in 1 925 000, keeps a number together)."""
    lines, cur = [], ""
    for word in [w for w in str(s).replace("\n", " ").split(" ") if w]:
        if cur and len(cur) + 1 + len(word) > chars:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def text_block(x, y, s, size=22, chars=30, fill=WHITE, anchor="middle", max_lines=4, gap=1.25):
    """Wrapped text from y down; a too long text ends in an ellipsis."""
    lines = wrap(s, chars)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;:") + "…"
    return "".join(text(x, y + i * size * gap, ln, size, fill, anchor) for i, ln in enumerate(lines))


def check(x, y, s=1.0, colour=GREEN):
    return (f'<path d="M{x - 18 * s:.1f} {y:.1f}l{12 * s:.1f} {12 * s:.1f}l{24 * s:.1f} {-26 * s:.1f}" '
            f'stroke="{colour}" stroke-width="{8 * s:.1f}"/>')


def cross(x, y, s=1.0, colour=RED):
    d = 14 * s
    return (f'<path d="M{x - d:.1f} {y - d:.1f}L{x + d:.1f} {y + d:.1f}M{x + d:.1f} {y - d:.1f}L{x - d:.1f} {y + d:.1f}" '
            f'stroke="{colour}" stroke-width="{8 * s:.1f}"/>')


def verdict(ok, x=360, y=40):
    """A big tick or cross in the top right corner."""
    return check(x, y, 1.2) if ok else cross(x, y, 1.1)


def progress(results, total, y=26):
    """A dot per question: green right, red wrong, white the one asked now,
    grey those still to come."""
    if not total:
        return ""
    step = min(28, 300 / max(total, 1))
    x0 = W / 2 - step * (total - 1) / 2
    out = ""
    for i in range(total):
        if i < len(results):
            colour, r = (GREEN if results[i] else RED), 7
        elif i == len(results):
            colour, r = WHITE, 8
        else:
            colour, r = DIM, 7
        out += f'<circle cx="{x0 + i * step:.1f}" cy="{y}" r="{r}" fill="{colour}"/>'
    return out


def choices(options, top=200, picked=None, correct=None, size=20, letters="ABC"):
    """Answer boxes A, B, C under each other from `top` down. After the
    answer the right box turns green, and a wrong pick red."""
    n = len(options)
    gap = 10
    box_h = (H - 14 - top - gap * (n - 1)) / n
    chars = int((W - 100) / (size * 0.52))
    lines = max(1, int((box_h - 12) // (size * 1.2)))
    out = ""
    for i, (letter, option) in enumerate(zip(letters, options)):
        y = top + i * (box_h + gap)
        edge, fill = GREY, "#111"
        if correct is not None and i == correct:
            edge, fill = GREEN, "#123322"
        elif picked is not None and i == picked:
            edge, fill = RED, "#3a1616"
        out += (f'<rect x="14" y="{y:.1f}" width="{W - 28}" height="{box_h:.1f}" rx="12" '
                f'fill="{fill}" stroke="{edge}" stroke-width="3"/>')
        out += text(40, y + box_h / 2 + 9, letter, 26, WHITE if edge == GREY else edge, weight="bold")
        rows = wrap(option, chars)[:lines]
        y0 = y + box_h / 2 - (len(rows) - 1) * size * 0.6 + size * 0.35
        out += "".join(text(66, y0 + k * size * 1.2, r, size, WHITE, "start") for k, r in enumerate(rows))
    return out


def score(correct, total):
    """The end of a quiz: the score, big, and a row of the answers."""
    ratio = correct / total if total else 0
    colour = GREEN if ratio >= 0.8 else (BLUE if ratio >= 0.5 else WHITE)
    out = text(W / 2, 205, f"{correct} / {total}", 96, colour, weight="bold")
    if ratio == 1:
        out += "".join(_star(W / 2 + dx, 290, 22, GREEN) for dx in (-70, 0, 70))
    return out


def _star(cx, cy, r, colour):
    import math
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = math.radians(-90 + i * 36)
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{colour}"/>'


def skill_name(skill):
    """The skill's name in the current language, from its skill.json."""
    root = Path(skill.root_dir) / "locale" if getattr(skill, "root_dir", None) else None
    lang = (getattr(skill, "lang", "") or "").lower()
    try:
        for d in root.iterdir():
            if d.name.lower() == lang:
                return json.loads((d / "skill.json").read_text(encoding="utf-8")).get("name", "")
    except Exception:
        pass
    return ""


class QuizScreen:
    """What one quiz or lesson shows. Made at its start; every method does
    nothing when there is no screen or pictures are turned off."""

    def __init__(self, skill=None, total=None):
        """QuizScreen() without a skill is one that is off - what a skill
        uses before any quiz has started."""
        self.skill = skill
        self.total = total
        self.results = []
        self.on = False
        self._shown = False
        self._ended = False
        try:
            if skill is not None and skill.settings.get("show_pictures", True):
                self.on = bool(skill.gui.connected)
        except Exception:
            self.on = False

    # -- pictures --------------------------------------------------------
    def show(self, body, dots=True):
        if not self.on or self._ended:
            return
        bar = progress(self.results, self.total) if dots else ""
        try:
            if not self._shown:
                self.skill.gui["title"] = skill_name(self.skill)
                self.skill.gui["caption"] = ""
                self.skill.gui["fill"] = "PreserveAspectFit"
                self.skill.gui["background_color"] = "#000000"
            self.skill.gui["image"] = data_uri(svg(bar + body))
            if not self._shown:
                self.skill.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
                self._shown = True
        except Exception as e:  # a screen must never break the quiz
            self.skill.log.debug(f"screen: {e}")

    def question(self, body):
        self.show(body)

    def answered(self, body, ok):
        """The question's picture with the answer, and the dot coloured."""
        self.results.append(bool(ok))
        self.show(body + verdict(ok))

    def finish(self, correct, total):
        self.results = self.results[:total]
        self.show(score(correct, total), dots=bool(self.total))
        self.end(RELEASE_AFTER)

    def end(self, after=0):
        """Back to the face - now, or once the score has been seen."""
        if not self._shown or self._ended:
            self._ended = True
            return
        self._ended = True
        if after:
            timer = threading.Timer(after, self._release)
            timer.daemon = True
            timer.start()
        else:
            self._release()

    def _release(self):
        if getattr(self.skill, "_screen", None) not in (None, self):
            return  # a new quiz has the screen now
        try:
            self.skill.gui.release()
        except Exception:
            pass
