# Development

## Architecture at a glance

- `trivia.py` - the questions without OVOS: loading `data/wikidata.json` and
  `data/own.json`, picking a round, and finding which option an answer means
  (`picked_option()`: the option said whole, a telling part of it, or close
  enough for STT's slips). Plain functions, easy to test.
- `__init__.py` - the skill: the two intents (a round, a round on one
  category), asking, grading (option words, a number said as words, or the
  letter in a short answer), the score. Stop and no-answer handling is the
  same as in the `*-practice` skills.
- `screen.py` - the quiz on the screen, the same file as in the `*-practice`
  skills, so a quiz looks the same everywhere.

## The Wikidata questions

```bash
python tools/build_questions.py
```

One SPARQL query per kind and type (one big query times out), answers cached
in `/tmp` so a rerun after a timeout continues. A question is kept when its
subject is well known (sitelinks), it has exactly one answer, and it isn't
in `BLOCK`; at most two questions share an answer. Then every name is fetched
in every Emkay language, junk labels are dropped, and the result is written
to `data/wikidata.json`. Read the result through before committing - see the
README for what was left out and why.

The question's words are a dialog per kind (`q_painting.dialog` ...), so they
read naturally in every language; the subject and the options are names.

## Our own questions

`data/own.json`: per question an id, a category, the question and three
options (right one first) in every language. Add one by adding it in all
twelve languages - `tests/test_trivia.py` checks.

## Setup and tests

```bash
pip install -e ".[test]"
pytest tests/
python tools/screens.py      # docs/screens.svg for the README
```

## Versioning and releasing

The version is `version` in `pyproject.toml`. Pushing a tag `vX.Y.Z` that
matches it runs the tests, publishes to PyPI (trusted publishing) and makes a
GitHub release - see `.github/workflows/publish.yml`.
