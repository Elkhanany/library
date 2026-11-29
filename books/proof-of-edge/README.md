# Proof of Edge

A hands-on workshop in quantitative trading. Participants build a small research toolkit in Python, on the standard open-source libraries, and use it to decide what a real $100,000 portfolio should hold. Every result is tested, and every decision is written down.

The workshop is in draft. Sessions 0 to 4 are written and their code runs. `PLAN.md` specifies all 31 sessions.

## What is here

```
PLAN.md          the plan of record: modules, sessions, candidates, data, sources
CONVENTIONS.md   how sessions and code are written
chapters/        the session guides, one markdown file per session
lab/             the reference code participants build
  pyproject.toml   the edgelab package and its dependencies
  edgelab/         the reference modules, one or more per session
  tests/           the specification: known-answer tests, no network needed
  notebooks/       one notebook per session, as Python files with # %% cells
```

The session guides are in `chapters/` so that the library's style checkers read them:

```bash
python3 tools/prosecheck.py proof-of-edge
python3 tools/stylecheck.py proof-of-edge
```

The folder has no `book.json`, so the library's site build does not pick it up yet.

## Run the reference code

From `books/proof-of-edge/lab`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python notebooks/s01_open_the_account.py
```

The tests need no network. The notebooks download prices from Yahoo Finance and factors from the Kenneth R. French Data Library on their first run, then read them from `data/cache/`.

## Keeping the numbers honest

Every output quoted in a session guide comes from running its notebook on the fixed window of January 1, 2015, to December 31, 2025. After any change to `edgelab` or a notebook, rerun the notebook and compare its output with the guide.

Two checks were run on the drafted sessions:

- Every output line quoted in Sessions 1 to 4 appears in a fresh run of its notebook.
- A project built only from the code listings in the guides passes all 18 tests and runs all four notebooks.

On a fresh download, Yahoo's adjusted prices can differ in their last decimal places. Results then match the guides to the precision shown, with occasional differences in the fourth decimal place. The guides say "similar to the following" for that reason.
