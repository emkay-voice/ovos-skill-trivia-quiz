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
"""Questions answered through converse, not get_response().

get_response() waits in a second ("killable") thread and hands the answer
back through shared dictionaries. Where there are no real threads (Emkay in
the browser) that came apart: an old answer was handed back to every later
question, and "stop" never reached the wait. Here the question is spoken,
the skill makes itself active, and the user's next utterance comes to
converse(), which hands it to the waiting question - one Event per session,
nothing else. "stop" (ovos-core's stop pipeline comes before converse) wakes
the same Event, so a question ends at once.

The same file is in every quiz skill of emkay-voice; keep them alike.
"""
import threading

from ovos_bus_client.message import Message
from ovos_bus_client.session import SessionManager

#: Seconds to wait for an answer before listening once more.
ANSWER_WAIT = 20


def session_id(message):
    try:
        return SessionManager.get(message).session_id
    except Exception:  # no usable session in the message
        return "default"


class Asking:
    """Mixed into a ConversationalSkill. The skill calls listen_for_answer()
    where it used to call get_response(), and wake(session_id) on stop."""

    def _waiters(self):
        waiters = self.__dict__.get("_asking_waiters")
        if waiters is None:
            waiters = self.__dict__["_asking_waiters"] = {}
        return waiters

    def _waiter(self, sid):
        return self._waiters().setdefault(sid, {"event": threading.Event(), "answer": None, "open": False})

    def listen_for_answer(self, dialog="", data=None, num_retries=2, message=None):
        """Say the question and wait for the next thing the user says.
        Returns it, or None when nothing came after num_retries more
        listening windows, or when wake() ended the wait."""
        message = message or Message("")
        sid = session_id(message)
        waiter = self._waiter(sid)
        waiter["answer"] = None
        waiter["event"].clear()
        waiter["open"] = True
        try:
            self.keep_active()
            if dialog:
                self.speak_dialog(dialog, data or {}, expect_response=True, wait=True)
            else:
                self.bus.emit(message.forward("mycroft.mic.listen"))
            tries = 0
            while not waiter["event"].wait(self._answer_wait()):
                tries += 1
                if tries > num_retries:
                    break
                self.keep_active()
                self.bus.emit(message.forward("mycroft.mic.listen"))
            return waiter["answer"]
        finally:
            waiter["open"] = False

    def _answer_wait(self):
        try:
            return float(self.config_core.get("skills", {}).get("get_response_timeout", ANSWER_WAIT))
        except Exception:
            return ANSWER_WAIT

    def wake(self, sid=None):
        """End the wait of a question (of one session, or of all)."""
        for key, waiter in list(self._waiters().items()):
            if sid is None or key == sid:
                waiter["answer"] = None
                waiter["event"].set()

    def keep_active(self):
        try:
            self.activate()
        except Exception:
            pass

    def leave(self):
        """Out of the active skills: what is said is everybody's again."""
        try:
            self.deactivate()
        except Exception:
            pass

    # -- converse: ovos-core asks the active skills first ---------------------

    def can_converse(self, message=None):
        waiter = self._waiters().get(session_id(message))
        return bool(waiter and waiter["open"])

    def converse(self, message=None):
        waiter = self._waiters().get(session_id(message))
        utterances = (message.data.get("utterances") if message else None) or []
        if not (waiter and waiter["open"] and utterances and utterances[0]):
            return False
        waiter["answer"] = utterances[0]
        waiter["open"] = False
        waiter["event"].set()
        return True
