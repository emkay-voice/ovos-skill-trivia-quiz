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

"""Writes data/wikidata.json: trivia questions made from Wikidata (CC0), with
every name in every Emkay language - who painted, who wrote, who composed,
which country a landmark is in, whose capital, which currency, which
language.

The skill never calls Wikidata itself - this script is run by hand when the
questions should be refreshed, the result is looked through, and committed.

    python tools/build_questions.py

Only well known things are taken (many Wikipedia articles = many sitelinks),
only those with exactly one answer, and only names that look like names
(community data has the odd vandalised label). BLOCK lists what was left
out on review, with why.
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = "emkay-voice trivia-quiz data build (https://github.com/emkay-voice/ovos-skill-trivia-quiz)"

LANGS = {"ca-ES": ["ca"], "da-DK": ["da"], "de-DE": ["de"], "en-US": ["en"], "es-ES": ["es"],
         "eu-ES": ["eu"], "fr-FR": ["fr"], "gl-ES": ["gl"], "it-IT": ["it"], "nl-NL": ["nl"],
         "pt-BR": ["pt-br", "pt"], "pt-PT": ["pt"], "sv-SE": ["sv"], "nb-NO": ["nb", "no"]}
WD_LANGS = sorted({c for codes in LANGS.values() for c in codes})

# Left out on review, with why.
_NOT_FOR_FAMILIES = "not for a family quiz"
_FAITH = "a holy text - 'who wrote it' is a matter of faith, not trivia"
_CONTESTED = "the answer is politically contested"
_OBSCURE = "too obscure for a casual game"
_OUTDATED = "the answer has changed or is changing"
_UNCLEAR = "the question has no single clear answer"
BLOCK = {
    # paintings
    "Q334138": _NOT_FOR_FAMILIES, "Q152867": _NOT_FOR_FAMILIES, "Q737062": _NOT_FOR_FAMILIES,
    "Q152509": _NOT_FOR_FAMILIES, "Q727875": _NOT_FOR_FAMILIES, "Q1150997": _NOT_FOR_FAMILIES,
    "Q636537": _NOT_FOR_FAMILIES, "Q910199": _NOT_FOR_FAMILIES,
    # books
    "Q19786": _FAITH, "Q9184": _FAITH, "Q8276": _FAITH, "Q107388": _FAITH, "Q39939": _FAITH,
    "Q34990": _FAITH, "Q42040": _FAITH, "Q37293": _FAITH, "Q40309": _FAITH, "Q46802": _FAITH,
    "Q48203": _FAITH, "Q80355": _FAITH, "Q128620": _FAITH, "Q4579": _FAITH, "Q123808": _FAITH,
    "Q51613": _FAITH, "Q131104": _FAITH, "Q727413": _FAITH, "Q131115": _FAITH, "Q155980": _FAITH,
    "Q134425": _FAITH,
    "Q48244": _NOT_FOR_FAMILIES, "Q47228": _NOT_FOR_FAMILIES, "Q127149": _NOT_FOR_FAMILIES,
    "Q181937": _UNCLEAR,
    # compositions: national anthems and TV scores (obscure composers), traditional songs,
    # numbered works with no name of their own, songs with several writers
    "Q49617": _OBSCURE, "Q41180": _OBSCURE, "Q44696": _OBSCURE, "Q44042": _OBSCURE, "Q156136": _OBSCURE,
    "Q170601": _OBSCURE, "Q130865": _OBSCURE, "Q45788": _OBSCURE, "Q187": _OBSCURE, "Q199739": _OBSCURE,
    "Q166350": _OBSCURE, "Q199506": _OBSCURE, "Q202166": _OBSCURE, "Q193873": _OBSCURE, "Q864979": _OBSCURE,
    "Q336321": _OBSCURE, "Q215729": _OBSCURE, "Q48741246": _OBSCURE, "Q208048": _OBSCURE,
    "Q85808226": _OBSCURE, "Q65980843": _OBSCURE, "Q18288": _OBSCURE, "Q747869": _OBSCURE,
    "Q301934": _OBSCURE, "Q131718": _OBSCURE,
    "Q1131225": _OBSCURE, "Q607773": _OBSCURE, "Q331969": _OBSCURE, "Q203048": _OBSCURE, "Q141005": _OBSCURE,
    "Q28874403": _OBSCURE, "Q472018": _OBSCURE, "Q714119": _OBSCURE, "Q838976": _OBSCURE, "Q154968": _OBSCURE,
    "Q890692": _FAITH, "Q700867": _NOT_FOR_FAMILIES,
    "Q246433": _UNCLEAR, "Q231390": _UNCLEAR, "Q146113": _UNCLEAR, "Q1046985": _UNCLEAR, "Q674738": _UNCLEAR,
    "Q211939": _UNCLEAR, "Q478928": _UNCLEAR, "Q11989": _UNCLEAR, "Q188709": _UNCLEAR,
    "Q157489": _UNCLEAR, "Q12008": _UNCLEAR, "Q780394": _UNCLEAR,
    # landmarks
    "Q12192963": _CONTESTED, "Q172077": _CONTESTED, "Q134821": _CONTESTED, "Q3906600": _CONTESTED,
    "Q83101": _CONTESTED, "Q7341": _NOT_FOR_FAMILIES,
    "Q1143049": _OBSCURE, "Q1030463": _OBSCURE, "Q29962": _OBSCURE, "Q200200": _OBSCURE, "Q180773": _OBSCURE,
    "Q156093": _OBSCURE, "Q192541": _OBSCURE, "Q44112": _OBSCURE, "Q170047": _OBSCURE, "Q5680": _OBSCURE,
    "Q168518": _OBSCURE, "Q101583": _OBSCURE, "Q173532": _OBSCURE, "Q185562": _OBSCURE, "Q5724": _OBSCURE,
    "Q192981": _OBSCURE, "Q193325": _OBSCURE, "Q42258": _OBSCURE, "Q163607": _UNCLEAR,
    "Q41150": _UNCLEAR, "Q484458": _OUTDATED,
    # capitals
    "Q1218": _CONTESTED, "Q5465": _UNCLEAR, "Q37701": _UNCLEAR,
    # currencies (by country)
    "Q414": _OUTDATED, "Q717": _OUTDATED, "Q419": _OUTDATED, "Q858": _OUTDATED,
    "Q1049": _OUTDATED, "Q1016": _OUTDATED,
}
# languages (by country): the official language is disputed, changing, or
# there is none in law
BLOCK_LANGUAGE = {"Q148": _UNCLEAR, "Q1032": _OUTDATED, "Q408": _UNCLEAR, "Q145": _UNCLEAR}

# kind: (category, query, types, max questions). A query with {type} is run
# once per type (one big query times out); each gives ?item ?answer ?sl.
KINDS = {
    "painting": ("art", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wikibase:sitelinks ?sl. FILTER(?sl > 35)
          ?item wdt:P170 ?answer.
        }}""", ["Q3305213"], 60),
    "book": ("books", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wikibase:sitelinks ?sl. FILTER(?sl > 75)
          ?item wdt:P50 ?answer.
        }}""", ["Q7725634", "Q8261", "Q25379", "Q5185279"], 80),
    "composition": ("music", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wikibase:sitelinks ?sl. FILTER(?sl > 25)
          ?item wdt:P86 ?answer.
        }}""", ["Q105543609", "Q207628", "Q1344", "Q9734", "Q1259759"], 44),
    "landmark": ("geography", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wikibase:sitelinks ?sl. FILTER(?sl > 70)
          ?item wdt:P17 ?answer.
        }}""", ["Q570116", "Q4989906", "Q12518", "Q23413", "Q16560", "Q2977", "Q32815", "Q44539",
                "Q839954", "Q12280", "Q179700", "Q162875", "Q54831", "Q11303", "Q1440300", "Q33506",
                "Q57821", "Q16970", "Q12516"], 80),
    "capital": ("geography", """
        SELECT ?item ?answer ?sl WHERE {{
          ?answer wdt:P31 wd:{type}; wdt:P36 ?item; wikibase:sitelinks ?sl. FILTER(?sl > 250)
        }}""", ["Q3624078"], 80),
    "currency": ("geography", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wdt:P38 ?answer; wikibase:sitelinks ?sl. FILTER(?sl > 250)
        }}""", ["Q3624078"], 60),
    "language": ("geography", """
        SELECT ?item ?answer ?sl WHERE {{
          ?item wdt:P31 wd:{type}; wdt:P37 ?answer; wikibase:sitelinks ?sl. FILTER(?sl > 250)
        }}""", ["Q3624078"], 60),
}
# One answer may be the answer to many questions (the euro, van Gogh); at most
# this many questions share an answer, so a round isn't all van Gogh.
MAX_PER_ANSWER = 2


def sparql(query):
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read())["results"]["bindings"]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))


def qid(binding):
    return binding["value"].rsplit("/", 1)[1]


def labels(qids):
    """{qid: {emkay lang: label}} - only languages that have a label."""
    out = {}
    qids = sorted(qids)
    langs = ", ".join(f'"{c}"' for c in WD_LANGS)
    for i in range(0, len(qids), 150):
        values = " ".join(f"wd:{q}" for q in qids[i:i + 150])
        raw = {}
        for r in cached_sparql(f"labels:{values}", f"""SELECT ?item ?text WHERE {{ VALUES ?item {{ {values} }}
                            ?item rdfs:label ?text FILTER(lang(?text) IN ({langs})) }}"""):
            raw.setdefault(qid(r["item"]), {})[r["text"]["xml:lang"]] = r["text"]["value"]
        for q, by_code in raw.items():
            for lang, codes in LANGS.items():
                for code in codes:
                    label = re.sub(r"\s*\([^)]*\)\s*$", "", by_code.get(code, ""))
                    if good_label(label):
                        out.setdefault(q, {})[lang] = label
                        break
    return out


def good_label(label):
    """A name, not junk: not too long, no Q-ids, no digits-only, no
    sentence-like run of many words."""
    return (0 < len(label) <= 50 and not re.fullmatch(r"Q\d+|[\d\W]+", label)
            and len(label.split()) <= 7)


CACHE = Path("/tmp/trivia-build-cache.json")


def cached_sparql(key, query):
    """sparql(), remembered in /tmp between runs - the service is slow and a
    rerun after one timeout needn't fetch everything again."""
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    if key not in cache:
        cache[key] = sparql(query)
        CACHE.write_text(json.dumps(cache))
        time.sleep(2)
    return cache[key]


def build_kind(kind, query, types, limit):
    by_item = {}
    rows = []
    for t in types:
        try:
            rows += cached_sparql(f"{kind}:{t}", query.format(type=t))
        except Exception as e:  # one slow type mustn't stop the build
            print(f"  {kind}: {t} skipped ({e.__class__.__name__}) - run again to retry")
    for r in rows:
        item, answer = qid(r["item"]), qid(r["answer"])
        entry = by_item.setdefault(item, {"answers": set(), "sl": int(r["sl"]["value"])})
        entry["answers"].add(answer)
        entry["sl"] = max(entry["sl"], int(r["sl"]["value"]))
    block = BLOCK_LANGUAGE if kind == "language" else BLOCK
    pairs = [(item, next(iter(e["answers"])), e["sl"]) for item, e in by_item.items()
             if len(e["answers"]) == 1 and item not in block]
    pairs.sort(key=lambda p: -p[2])
    per_answer, kept = {}, []
    for item, answer, sl in pairs:
        if per_answer.get(answer, 0) >= MAX_PER_ANSWER:
            continue
        per_answer[answer] = per_answer.get(answer, 0) + 1
        kept.append((item, answer))
        if len(kept) >= limit:
            break
    return kept


def main():
    kinds = {}
    for kind, (category, query, types, limit) in KINDS.items():
        kinds[kind] = {"category": category, "pairs": build_kind(kind, query, types, limit)}
        print(f"{kind}: {len(kinds[kind]['pairs'])}")
    names = labels({q for k in kinds.values() for pair in k["pairs"] for q in pair})
    out = {"source": "Wikidata (CC0), https://www.wikidata.org - made by tools/build_questions.py",
           "names": {}, "kinds": {}}
    for kind, k in kinds.items():
        questions = [{"subject": s, "answer": a} for s, a in k["pairs"]
                     if s in names and a in names and "en-US" in names[s] and "en-US" in names[a]
                     and names[s]["en-US"] != names[a]["en-US"]]
        out["kinds"][kind] = {"category": k["category"], "questions": questions}
        for q in questions:
            out["names"][q["subject"]] = names[q["subject"]]
            out["names"][q["answer"]] = names[q["answer"]]
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "wikidata.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                 encoding="utf-8")
    print("data/wikidata.json:", sum(len(k["questions"]) for k in out["kinds"].values()), "questions,",
          len(out["names"]), "names")


if __name__ == "__main__":
    main()
