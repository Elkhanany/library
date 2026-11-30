# Proof of Edge

A hands-on workshop in quantitative trading. Participants build a small research toolkit in Python, on the standard open-source libraries, and use it to decide what a real $100,000 portfolio should hold. Every result is tested, and every decision is written down.

The workshop is in draft. Sessions 0 to 20 (Modules 0 to IV) are written and their code runs. `PLAN.md` specifies all 34 sessions, the objectives and checkpoint of each module, and what participants build by the end: a tested package, a Portfolio Decision Dossier and a paper-trading record.

## What is here

```
PLAN.md          the plan of record: modules, sessions, candidates, data, sources
CONVENTIONS.md   how sessions and code are written
chapters/        the session guides, one markdown file per session
tools/           checkguides.py: checks the guides against the code and its output
lab/             the reference code participants build
  pyproject.toml   the edgelab package and its dependencies
  constraints.txt  the exact library versions every quoted output was produced with
  snapshots/       frozen public data, so results match the guides
  audit_case/      the flawed strategy audited in Session 14
  edgelab/         the reference modules, one or more per session
  tests/           the specification: known-answer tests, no network needed
  notebooks/       one notebook per session, as Python files with # %% cells
```

The session guides are in `chapters/` so that the library's style checkers read them:

```bash
python3 tools/prosecheck.py proof-of-edge
python3 tools/stylecheck.py proof-of-edge
```

The library site publishes the workshop from these files. `book.json` describes it to the library, and `tools/poe.py`, in the repository's own `tools/`, turns `PLAN.md` and `chapters/` into `curriculum.json` and the session pages in `src/`. Only `src/_landing.html`, the workshop's front page, is written by hand. After a guide or the plan changes, run from the repository root:

```bash
python3 tools/poe.py                       # add --through N to publish only Sessions 0 to N
python3 tools/webbuild.py proof-of-edge    # this book's pages, then the shelf, the bar and the app layer
```

## Run the reference code

From `books/proof-of-edge/lab`:

Use Python 3.13, the version the outputs were produced with. Versions 3.12 to 3.14 work. Version 3.15 does not yet, because vectorbt has no build for it.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]" -c constraints.txt
pytest
python notebooks/s01_open_the_account.py
```

The tests need no network. The notebooks download prices from Yahoo Finance, factors and sorted portfolios from the Kenneth R. French Data Library, and filings from SEC EDGAR on their first run, then read prices and factors from `data/cache/`. EDGAR requires an identity: set `EDGAR_IDENTITY` to your name and email address before running Sessions 5 and 6.

## Keeping the numbers honest

Every output quoted in a session guide comes from running its notebook on the fixed window of January 1, 2015, to December 31, 2025. After any change to `edgelab` or a notebook, rerun the notebook and compare its output with the guide.

`tools/checkguides.py` runs two checks. Run it from the repository root after any change:

```bash
EDGAR_IDENTITY="Your Name you@example.com" python books/proof-of-edge/tools/checkguides.py
```

- **Outputs.** Every line of every output block in a guide appears in a fresh run of its notebook. For Sessions 1 to 20, that is 863 lines.
- **Listings.** A project built only from the code listings in the guides, as a participant builds it, passes all 130 tests and runs all 20 notebooks.

The listings check depends on one writing rule: the sentence before each module listing names the file it belongs in, for example `edgelab/signals.py`.

Yahoo re-adjusts its whole adjusted-close history after every new dividend. A fresh download therefore has different adjusted-close levels from the cached one, and its percentage changes can differ in the last decimal places through rounding. Results then match the guides to the precision shown, with occasional differences in the fourth decimal place. The guides say "similar to the following" for that reason. Never splice adjusted prices from two downloads made on different dates.
