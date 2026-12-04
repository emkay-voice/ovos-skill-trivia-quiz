# <img src='icon.png' card_color='#F39C12' width='50' height='50' style='vertical-align:bottom'/> Trivia Quiz — a design document, not a working skill yet

**Status: idea and architecture stage.** Deliberately NOT part of the
`*-practice` family - a genuine category distinction, not just a
naming choice. The `*-practice` skills (math, science, geography, ...)
drill well-defined facts with exactly one correct answer, generated
from clean structured data this project controls and can quality-
check line by line. Trivia is different in kind: casual, general-
knowledge, fun-first, drawing on someone else's pre-written question
bank of necessarily uneven quality. Treating it as a separate "quiz/
game" category rather than folding it into `*-practice` keeps that
honest, same reasoning already applied when `ovos-skill-convert` and
`ovos-skill-calculator` stayed separate despite both being "math."

## The idea

A general-knowledge trivia game - multiple categories (science,
geography, history, entertainment, etc), a round of N questions,
score at the end. Casual game framing rather than educational drilling
- "quiz me" for a practice skill implies "help me learn this", "quiz
me" for this skill means "let's play a game."

## Architecture: hybrid, following `ovos-skill-sound-like`'s own precedent

This project already solved exactly this shape of problem once:
`ovos-skill-sound-like` bundles a small offline core (so the skill
always works, no setup, no network dependency) with an OPTIONAL online
fallback (freesound.org, only if the user configures an API key) for
broader coverage beyond what's bundled. This skill should follow the
identical pattern:

- **Always works offline**: a bundled, curated snapshot of vetted
  questions - not the full unfiltered upstream set (see "data
  curation" below for why).
- **Optionally richer if online**: live-fetch additional questions
  from the Open Trivia Database API when a network connection is
  available, for more variety than the bundled set alone - entirely
  optional, same as sound-like's freesound.org key.

## Where the data comes from

**[Open Trivia Database](https://opentdb.com)** - free, no API key
required, **CC BY-SA 4.0** licensed, ~4,000+ community-contributed
questions across 23+ categories. Real, legitimate, well-documented.

**Ruled out explicitly: jService / Jeopardy-format APIs.** Even though
presented as an open API, the underlying question content originates
from a copyrighted, currently-airing TV show - the same category of
concern already applied to ruling out Trivial Pursuit itself for this
idea. Not used here, for the same reason.

## The real work before bundling anything: data curation

CC BY-SA 4.0 permits bundling a snapshot with attribution and share-
alike compliance (a `CREDITS.md` noting the source and license, same
diligence `ovos-skill-sound-like` applied to its audio sources) - the
license isn't the blocker. The blocker is quality: community-
contributed trivia databases are known to contain occasional wrong,
outdated, or poorly-worded questions, and haven't had this project's
usual line-by-line review applied (the same kind of review that caught
Danish false-friend traps in `ovos-skill-convert` and
`ovos-skill-tuning-fork`, or that declined specific joke categories
outright in earlier translation work on `ovos-skill-icanhazdadjokes`).
Before bundling: review and trim to a curated subset rather than
including the full ~4,000 questions unfiltered, same "own the data
you ship" standard as every other bundled dataset in this project
family.

## Format note: multiple choice vs. spoken free-form answer

Open Trivia DB questions come with `correct_answer` and
`incorrect_answers` - built for a MULTIPLE CHOICE UI. For a voice
skill, this needs a real design decision:
- Read out 2-4 options, listen for which one was chosen (closer to
  the source format, but awkward to speak naturally - "is it A, B,
  C, or D" doesn't fit a voice-first experience as well as it fits a
  screen).
- Or grade a free-form spoken answer against `correct_answer` via
  text similarity (matches this project's other quiz skills' UX more
  closely, but a wrong-but-close phrasing risks being marked
  incorrect unfairly - a real tradeoff, not a solved problem, worth a
  second opinion before choosing).

## Example exercises

```
"start a trivia quiz"
"quiz me on science trivia"
"start et trivia spil"
```

## Category
**Entertainment**

## Tags
#trivia #quiz #game #idea #design-doc

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
