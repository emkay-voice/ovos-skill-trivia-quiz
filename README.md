# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-trivia-quiz/main/icon.png' card_color='#F39C12' width='50' height='50' style='vertical-align:bottom'/> Trivia Quiz

A general-knowledge game: a round of ten questions about art, books, music,
geography, nature, everyday things and Emkay itself. Each question has
three options, and you answer A, B or C. Fully offline, in all of Emkay's
languages.

Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

[![Build](https://github.com/emkay-voice/ovos-skill-trivia-quiz/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-trivia-quiz/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-trivia-quiz.svg)](https://pypi.org/project/ovos-skill-trivia-quiz/)

<p align="center"><img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-trivia-quiz/main/docs/screens.svg" width="900" alt="Five screens: an art question with options A, B, C; the same with the right answer green; a nature question where A was picked and B was right; an Emkay question; the score, 9 of 10."></p>

## Examples

```
"start a trivia quiz"
"let's play trivia"
"quiz me on art trivia"
"geography trivia"
"music trivia"
"trivia about Emkay"
"lad os spille trivia"                  (Danish)
"trivia om kunst"                       (Danish)
```

Answer with the letter ("B") or with the answer itself ("van Gogh", "eight").
Say "stop" to end a round; a question nobody answers ends it too.

## A game, not a lesson

This is not one of the `*-practice` skills. Those drill well-defined facts
and teach before they ask; this is a casual game, for fun, for a family at
the table. The difference shows in the questions: three options to choose
from, a mix of subjects, and a score at the end.

## Where the questions come from

All questions ship with the skill - nothing is fetched while you play.

- **From [Wikidata](https://www.wikidata.org)** (CC0): who painted a famous
  painting, who wrote a classic book, who composed a well-known piece, which
  country a landmark is in, whose capital a city is, which currency and which
  official language a country has. `tools/build_questions.py` takes only
  well-known things, only those with one clear answer, and every name in every
  language; the two wrong options are other answers of the same kind.
  Community data isn't perfect, so the result was read through, and what
  didn't belong in a family game was left out - holy texts ("who wrote it" is
  faith, not trivia), contested places, national anthems with obscure
  composers, answers that are changing. The list, with the reason for each, is
  `BLOCK` in the script.
- **Our own** (`data/own.json`): questions written for this skill, in every
  language - how many hearts an octopus has, which mammal really flies, who
  wrote The Ugly Duckling, where Emkay's name comes from.

The game mixes the two, spreads a round over the kinds of questions, and
remembers the last rounds' questions so the next ones are new.

## On a screen

On a device with a screen - Emkay, a Mark II, any OVOS with a GUI - the
question and the three options are shown, the right one turns green and a
wrong pick red, a dot per question keeps the score, and the total comes at
the end. Without a screen it is the same game by voice: the options are read
out.

## Settings

| Setting | Default | |
|---|---|---|
| `questions_per_round` | 10 | How many questions a round has (3 to 30) |
| `show_pictures` | on | Show the questions on the screen |

**Time to think** (`answer_seconds`, 30 seconds): an answer is heard without the wake word,
however long you think – the listener's hybrid mode, through [ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening). After a quiet while it says "take your time", then "are you
still there?".

## Languages

English, Danish, German, Spanish, French, Italian, Dutch, Portuguese (Brazil
and Portugal), Catalan, Galician and Basque. Names from Wikidata are in every
language; a question is only asked in a language where all its names are.
Our own questions and the skill's texts are translated by hand or
machine-assisted - corrections are welcome.

## Install

```
pip install ovos-skill-trivia-quiz
```

## Category
**Entertainment**

## Tags
#trivia #quiz #game #general-knowledge #family

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-trivia-quiz/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

Questions made from [Wikidata](https://www.wikidata.org) (CC0).
