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

"""
Trivia quiz: a casual general-knowledge game - a round of questions, each
with three options (A, B, C), and the score at the end.

A game, not drilling: that is the *-practice skills' job. The questions are
Wikidata's facts turned into questions plus our own (see trivia.py and
README.md). On a screen the question and the three options are shown; you
answer by saying the letter or the option itself.
"""

import functools
import threading

from ovos_bus_client.message import Message
from ovos_bus_client.session import SessionManager
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType, PlayerState, Playlist
from ovos_workshop.decorators import intent_handler, ocp_featured_media, ocp_search
from ovos_workshop.skills.converse import ConversationalSkill
from ovos_workshop.skills.common_play import OVOSCommonPlaybackSkill
from numtag import Reason, UnsupportedLanguageError, tag_numbers

from .asking import Asking
from . import trivia as T
from .screen import QuizScreen, choices, text, text_block, GREY

LETTERS = "ABC"
DEFAULT_QUESTIONS = 10
# How many recent question ids are remembered, so the next rounds bring
# other questions.
REMEMBER = 120


class QuizStopped(Exception):
    """Raised inside a round once "stop" was requested for its session."""


class QuizAbandoned(Exception):
    """Raised when a question gets no answer (silence, timeout, "cancel")."""


# How many silent listening windows get_response() allows before it gives up
# (ovos-workshop's default, -1, never gives up on 7.x).
ASK_RETRIES = 2


def _session_id(message):
    try:
        return SessionManager.get(message).session_id
    except Exception:  # no usable session in the message
        return "default"


def stoppable(handler):
    """Marks an intent handler as stoppable: while it runs, can_stop()
    answers True for its session, and a stop for that session ends it."""
    @functools.wraps(handler)
    def wrapper(self, message, *args):
        sid = _session_id(message)
        state = self._stop_state()
        state["active"].add(sid)
        state["requested"].discard(sid)
        state["local"].sid = sid
        state["local"].message = message
        try:
            return handler(self, message, *args)
        except QuizStopped:
            self.log.info(f"stopped in session {sid}")
        except QuizAbandoned:
            self.log.info(f"no answer, ending in session {sid}")
            self.speak_dialog("quiz_no_answer")
        finally:
            screen = self.__dict__.get("_screen")
            if screen is not None:
                screen.end()
            state["active"].discard(sid)
            state["requested"].discard(sid)
            state["local"].sid = None
            state["local"].message = None
            self.leave()
    return wrapper


CATEGORY_COLOUR = {"geography": "#4f9de0", "art": "#e07bb5", "books": "#f0a64e", "music": "#c58ef0",
                   "nature": "#7ee0a0", "everyday": "#8aa1b1", "emkay": "#22a7f0"}


def question_picture(question_text, category_name, category, options, picked=None, correct=None):
    """The category on top, the question, and the three options as A/B/C."""
    body = text(200, 66, category_name.upper(), 16, CATEGORY_COLOUR.get(category, GREY), weight="bold")
    body += text_block(200, 102, question_text, 22, 32, "#fff", max_lines=3)
    return body + choices(options, top=180, picked=picked, correct=correct, size=19)


ICON = "https://raw.githubusercontent.com/emkay-voice/ovos-skill-trivia-quiz/main/icon.png"


class TriviaQuiz(Asking, ConversationalSkill, OVOSCommonPlaybackSkill):
    """A common play skill too: OCP takes every "play ...", so "let's play trivia"
    comes here through OCP's search, as a game (MediaType.GAME)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("supported_media", list(MediaType))   # OCP may not know it is a game
        kwargs.setdefault("skill_voc_filename", "trivia_skill")
        kwargs.setdefault("skill_icon", ICON)
        super().__init__(*args, playback_handler=self._ocp_play, **kwargs)

    # ------------------------------------------------------------------
    # Stop support (session-scoped) - as in the *-practice skills
    # ------------------------------------------------------------------

    def _stop_state(self):
        state = self.__dict__.get("_stop_state_data")
        if state is None:
            state = {"active": set(), "requested": set(), "local": threading.local()}
            self.__dict__["_stop_state_data"] = state
        return state

    def _raise_if_stopped(self):
        state = self._stop_state()
        sid = getattr(state["local"], "sid", None)
        if sid is not None and sid in state["requested"]:
            raise QuizStopped()

    def _ask(self, dialog="", data=None, num_retries=ASK_RETRIES, end_on_no_answer=True, **_):
        """Ask and wait for the answer through converse (asking.py), and end
        the quiz/lesson once stop was requested - before asking, and after
        the (then woken) wait.

        Listens at most num_retries more times for an answer, and when there
        is still none (or the user said "cancel"), ends the quiz via
        QuizAbandoned instead of asking the next question.
        end_on_no_answer=False is for prompts where silence means "go on"."""
        self._raise_if_stopped()
        message = getattr(self._stop_state()["local"], "message", None) or Message("")
        response = self.listen_for_answer(dialog=dialog, data=data, num_retries=num_retries, message=message)
        self._raise_if_stopped()
        if response:
            try:
                if self.voc_match(response, "cancel"):
                    response = None
            except Exception:  # no cancel words for this language
                pass
        if response is None and end_on_no_answer:
            raise QuizAbandoned()
        return response

    def can_stop(self, message) -> bool:
        return _session_id(message) in self._stop_state()["active"]

    def stop_session(self, session) -> bool:
        state = self._stop_state()
        if session.session_id in state["active"]:
            state["requested"].add(session.session_id)
            self.wake(session.session_id)   # a question waiting right now ends at once
            return True
        return False

    def initialize(self):
        self._recent = []  # ids of questions asked lately, newest last

    # ------------------------------------------------------------------
    # OCP: "play trivia", "lad os spille quiz"
    # ------------------------------------------------------------------

    def _title(self):
        return (self.__dict__.get("skill_aliases") or ["Trivia Quiz"])[0]

    def _entry(self, category, confidence):
        return MediaEntry(uri=f"trivia:{category or ''}", title=self._title(), image=ICON,
                          skill_icon=ICON, playback=PlaybackType.SKILL, media_type=MediaType.GAME,
                          match_confidence=confidence)

    @ocp_search()
    def search_trivia(self, phrase, media_type=MediaType.GENERIC):
        """"play trivia", "play a geography quiz" -> a round (of that category)."""
        if not self.voc_match(phrase, "trivia_skill"):
            return []
        game = media_type in (MediaType.GAME, MediaType.GENERIC)
        return [self._entry(self._category(phrase), 100 if game else 80)]

    @ocp_featured_media()
    def featured_trivia(self):
        playlist = Playlist(title=self._title(), image=ICON, skill_icon=ICON,
                            playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=100)
        playlist.add_entry(self._entry(None, 100))
        return playlist

    def _ocp_play(self, message=None):
        """OCP calls this and then marks the player PLAYING, so the round runs in
        its own thread and tells OCP when it is over."""
        message = message or Message("")
        uri = (message.data or {}).get("uri") or ((message.data or {}).get("media") or {}).get("uri") or ""
        category = uri.split(":", 1)[1] if uri.startswith("trivia:") else ""
        category = category if category in T.CATEGORIES else None
        threading.Thread(target=self._ocp_thread, args=(message, category), daemon=True).start()

    def _ocp_thread(self, message, category):
        try:
            self._ocp_round(message, category)
        finally:
            self._ocp_stopped()

    @stoppable
    def _ocp_round(self, message, category=None):
        self._play(category)

    def stop(self):
        """OCP's own stop ("stop" while OCP thinks we play): end every round."""
        state = self._stop_state()
        state["requested"].update(state["active"])
        self.wake()

    def _ocp_stopped(self):
        """Tell OCP the round is over, so "next", "pause" and "play" are its own again."""
        playing = getattr(self, "_playing", None)
        if playing is not None and playing.is_set():
            playing.clear()
            self.bus.emit(Message("ovos.common_play.player.state", {"state": PlayerState.STOPPED}))

    # ------------------------------------------------------------------
    # The screen
    # ------------------------------------------------------------------

    @property
    def screen(self):
        return self.__dict__.get("_screen") or QuizScreen()

    def _start_screen(self, total=None):
        self._screen = QuizScreen(self, total)
        return self._screen

    # ------------------------------------------------------------------
    # A round
    # ------------------------------------------------------------------

    def _dialog(self, name, data=None):
        return self.resources.load_dialog_file(name, data or {})[0]

    def _round_length(self):
        try:
            n = int(self.settings.get("questions_per_round", DEFAULT_QUESTIONS))
        except (TypeError, ValueError, AttributeError):
            n = DEFAULT_QUESTIONS
        return max(3, min(n, 30))

    def _question_text(self, q):
        if q["kind"] == "own":
            return q["text"]
        return self._dialog(f"q_{q['kind']}", {"subject": q["subject"]})

    def _spoken_number(self, response):
        """The last number said ('eight', 'tusind fire hundrede og fyrre'), or None."""
        try:
            mentions = tag_numbers(str(response), self.lang)
        except UnsupportedLanguageError:
            return None
        mentions = [m for m in mentions if Reason.ARTICLE not in m.reasons] or mentions
        for m in reversed(mentions):
            try:
                return float(m.value)
            except (TypeError, ValueError):
                continue
        return None

    def _picked(self, response, options):
        picked = T.picked_option(response, options)
        if picked is not None:
            return picked
        if all(o.replace(" ", "").isdigit() for o in options):  # 6 / 8 / 10: a number said as words
            number = self._spoken_number(response)
            for i, o in enumerate(options):
                if number is not None and float(o.replace(" ", "")) == number:
                    return i
        if len(T.normalize(response).split()) <= 3:
            for i, letter in enumerate(LETTERS):
                if self.voc_match(response, f"choice_{letter.lower()}"):
                    return i
        return None

    def _ask_question(self, q):
        question = self._question_text(q)
        category = self._dialog(f"category_{q['category']}")
        options = q["options"]
        self.screen.question(question_picture(question, category, q["category"], options))
        response = self._ask(dialog="ask", data={
            "question": question, "choice_a": options[0], "choice_b": options[1], "choice_c": options[2]})
        picked = self._picked(response, options)
        ok = picked == q["correct"]
        self.screen.answered(question_picture(question, category, q["category"], options, picked, q["correct"]), ok)
        if ok:
            self.speak_dialog("quiz_correct", wait=True)
        else:
            self.speak_dialog("trivia_wrong", {"letter": LETTERS[q["correct"]],
                                               "answer": options[q["correct"]]}, wait=True)
        return ok

    def _play(self, category=None):
        questions = T.pick_round(self.lang, self._round_length(), category, self._recent)
        self._recent = (self._recent + [q["id"] for q in questions])[-REMEMBER:]
        total = len(questions)
        self._start_screen(total)
        if category:
            self.speak_dialog("start_category", {"count": total,
                                                 "category": self._dialog(f"category_{category}")}, wait=True)
        else:
            self.speak_dialog("start", {"count": total}, wait=True)
        correct = sum(1 for q in questions if self._ask_question(q))
        self.screen.finish(correct, total)
        ratio = correct / total if total else 0
        dialog = ("finished_perfect" if correct == total else
                  "finished_good" if ratio >= 0.6 else "finished_ok")
        self.speak_dialog(dialog, {"correct": correct, "total": total})

    def _category(self, text):
        for category in T.CATEGORIES:
            if text and self.voc_match(text, f"category_{category}"):
                return category
        return None

    @intent_handler("play.intent")
    @stoppable
    def handle_play(self, message):
        self._play()

    @intent_handler("play_category.intent")
    @stoppable
    def handle_play_category(self, message):
        said = message.data.get("category") or ""
        category = self._category(said) or self._category(message.data.get("utterance", ""))
        if category is None:
            names = [self._dialog(f"category_{c}") for c in T.CATEGORIES]
            self.speak_dialog("category_not_understood", {
                "category": said, "categories": self._dialog("list_or", {
                    "items": ", ".join(names[:-1]), "last": names[-1]})})
            return
        self._play(category)
