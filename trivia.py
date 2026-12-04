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

"""The questions, without OVOS: loading them, picking a round, and finding
which of the three options an answer means.

Two kinds of questions, both shipped with the skill - nothing is fetched:

- data/wikidata.json - made from Wikidata (CC0) by tools/build_questions.py:
  who painted, wrote or composed something, which country a landmark is in,
  whose capital, currency or language. The question's words are a dialog
  (q_painting.dialog ...), the names come from Wikidata in every language,
  and the two wrong options are other answers of the same kind.
- data/own.json - our own questions, written for this skill, in every
  language, right option first.

A question for the skill is a dict: id, category, kind ("own" or a Wikidata
kind), either "text" (own) or "subject" (Wikidata), "options" (three strings)
and "correct" (the index of the right one).
"""
import json
import random
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
_WIKIDATA = json.loads((DATA / "wikidata.json").read_text(encoding="utf-8"))
_OWN = json.loads((DATA / "own.json").read_text(encoding="utf-8"))["questions"]
NAMES = _WIKIDATA["names"]
KINDS = _WIKIDATA["kinds"]
LANGS = sorted(_OWN[0]["question"])
CATEGORIES = ["geography", "art", "books", "music", "nature", "everyday", "emkay"]
# Share of a round that is our own questions, when there are enough.
OWN_SHARE = 0.4


def lang_key(lang):
    """Emkay's language code for `lang` ('en-us' -> 'en-US'); English when
    the language is not one of Emkay's."""
    lang = (lang or "en-US").replace("_", "-").lower()
    for key in LANGS:
        if key.lower() == lang:
            return key
    base = lang.split("-")[0]
    for key in LANGS:
        if key.lower().split("-")[0] == base:
            return key
    return "en-US"


def normalize(text):
    """Lower case, no accents, no punctuation, single spaces."""
    text = unicodedata.normalize("NFKD", str(text or "").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def _name(qid, lang):
    return NAMES.get(qid, {}).get(lang)


def wikidata_questions(lang, category=None):
    """Every Wikidata question that can be asked in `lang` (subject, answer
    and two other answers named in it), as (kind, subject qid, answer qid)."""
    key = lang_key(lang)
    out = []
    for kind, k in KINDS.items():
        if category and k["category"] != category:
            continue
        answers = {q["answer"] for q in k["questions"] if _name(q["answer"], key)}
        for q in k["questions"]:
            if not (_name(q["subject"], key) and _name(q["answer"], key)):
                continue
            others = {_name(a, key) for a in answers if a != q["answer"]} - {_name(q["answer"], key)}
            if len(others) >= 2:
                out.append((kind, q["subject"], q["answer"]))
    return out


def own_questions(lang, category=None):
    key = lang_key(lang)
    return [q for q in _OWN if (category is None or q["category"] == category) and key in q["question"]]


def make_wikidata_question(kind, subject, answer, lang):
    key = lang_key(lang)
    right = _name(answer, key)
    pool = sorted({_name(q["answer"], key) for q in KINDS[kind]["questions"]
                   if q["answer"] != answer and _name(q["answer"], key)} - {right})
    options = random.sample(pool, 2) + [right]
    random.shuffle(options)
    return {"id": f"{kind}:{subject}", "category": KINDS[kind]["category"], "kind": kind,
            "subject": _name(subject, key), "options": options, "correct": options.index(right)}


def make_own_question(q, lang):
    key = lang_key(lang)
    options = list(q["options"][key])
    right = options[0]
    random.shuffle(options)
    return {"id": f"own:{q['id']}", "category": q["category"], "kind": "own",
            "text": q["question"][key], "options": options, "correct": options.index(right)}


def pick_round(lang, count, category=None, avoid=()):
    """`count` questions for a round: about OWN_SHARE our own, the rest from
    Wikidata spread over its kinds, none in `avoid` (ids asked lately) when
    there are enough others, no two alike, in random order. Fewer than
    `count` when the category has fewer."""
    avoid = set(avoid)
    own = own_questions(lang, category)
    wiki = wikidata_questions(lang, category)
    fresh_own = [q for q in own if f"own:{q['id']}" not in avoid] or own
    fresh_wiki = [w for w in wiki if f"{w[0]}:{w[1]}" not in avoid] or wiki
    n_own = min(len(fresh_own), max(1, round(count * OWN_SHARE)) if fresh_wiki else count)
    picked = [make_own_question(q, lang) for q in random.sample(fresh_own, n_own)]
    # the rest from Wikidata, taking the kinds in turn so a round isn't all capitals
    by_kind = {}
    for w in fresh_wiki:
        by_kind.setdefault(w[0], []).append(w)
    for ws in by_kind.values():
        random.shuffle(ws)
    kinds = list(by_kind)
    random.shuffle(kinds)
    while len(picked) < count and any(by_kind.values()):
        for kind in kinds:
            if len(picked) >= count:
                break
            if by_kind[kind]:
                picked.append(make_wikidata_question(*by_kind[kind].pop(), lang))
    if len(picked) < count:  # not enough Wikidata ones: more of our own
        extra = [q for q in fresh_own if f"own:{q['id']}" not in {p["id"] for p in picked}]
        picked += [make_own_question(q, lang) for q in extra[:count - len(picked)]]
    random.shuffle(picked)
    return picked


def picked_option(response, options):
    """Which option the answer names, by its words: the option said back
    whole, or a telling part of it ('van gogh' for 'Vincent van Gogh').
    None when no option, or more than one, fits. Letters (A/B/C) are the
    skill's to check, with its .voc files."""
    said = normalize(response)
    if not said:
        return None
    opts = [normalize(o) for o in options]
    whole = [i for i, o in enumerate(opts) if o and re.search(rf"(?:^| ){re.escape(o)}(?= |$)", said)]
    if len(whole) == 1:
        return whole[0]
    if len(whole) > 1:  # "the bat" and "bat": the longest wins
        return max(whole, key=lambda i: len(opts[i]))
    # a part of an option that no other option has: 'grimm', 'van gogh'
    said_words = set(said.split())
    hits = []
    for i, o in enumerate(opts):
        own_words = set(o.split()) - {w for j, other in enumerate(opts) if j != i for w in other.split()}
        if any(len(w) > 3 and w in said_words for w in own_words):
            hits.append(i)
    if len(hits) == 1:
        return hits[0]
    # close enough to one option, for STT's small slips
    scores = [SequenceMatcher(None, said, o).ratio() for o in opts]
    best = max(range(len(opts)), key=lambda i: scores[i])
    if scores[best] >= 0.8 and sorted(scores)[-2] < 0.7:
        return best
    return None
