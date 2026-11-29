# Session 0: Set up the lab and see how quants work

This workshop teaches quantitative trading the way research teams practice it: in code, with standard open-source libraries, with tests, and with every decision written down. You build a small research toolkit, `edgelab`, one module per session. You use it to decide what a real $100,000 portfolio should hold.

In this session, you set up the tools and the project. You also see the workflow that practitioners describe, so that every later session has a place in it.

## Objectives

- Install Python, Git and an editor, and create the `my-edge` project.
- Install the workshop's libraries in an isolated environment.
- Run the test suite and read what a failing test tells you.
- Start a research journal.
- Place the workshop's sessions in the workflow professional quants describe.

## Before you begin

- You need a computer running macOS, Linux or Windows, and permission to install software.
- You do not need programming experience. Each session gives the code in full and explains it. You type it, run it and test it.
- Allow about 90 minutes.

## How the workshop runs

Each session follows the same loop. It is the research loop of a quant desk, compressed:

1. **Question.** One decision about the $100,000 account.
2. **Model.** The mathematics, derived, with every symbol defined.
3. **Library.** The standard open-source implementation, and what it assumes.
4. **Verify the library.** A known-answer test: reproduce the library's result another way before you trust it.
5. **Confirm the edge.** The statistical test the result must pass, with every trial counted.
6. **Decide.** The ledger changes, or does not, and the reason goes in your journal.

The code lives in two places, on purpose. Logic goes in the `edgelab` package, where tests check it. Notebooks only load data, call `edgelab` and print results. Research teams describe notebooks as the place where work starts and modules as the place it has to end up. Running cells out of order leaves a notebook in a state that nobody can reproduce, so this workshop keeps notebooks thin from the first day.

## How professional quants describe the work

The workflow below comes from talks by practitioners, collected for this workshop. Each source is listed at the end of the session with how its content was checked.

1. **Start from a question.** In Jane Street's 2025 talk on machine learning and markets, the process has four stages: exploration, data collection, modeling and productionization. It starts from a concrete question about the data, not from a model.
2. **Clean the data first, point in time.** The same talk describes fixing stock splits and ticker changes, building universes as they existed on each date, and cleaning a small sample by hand before scaling up. Session 10 is about this.
3. **Fit the simplest model first.** Start with linear regression and add complexity only as the features justify it. Sessions 3 and 27 follow that order.
4. **Count every trial.** Campbell Harvey argues that a new factor needs a t-statistic of about 3, not 2, because of how many tests the field has run. Marcos López de Prado argues for deflating a Sharpe ratio by the number of trials and for purging overlapping data from cross-validation. Sessions 4, 12 and 13 put both into code.
5. **Turn forecasts into positions.** In the Jane Street talk, a model that makes predictions is "halfway done" until those predictions become trades. Session 16 builds that step.
6. **Size, combine and control risk.** Sessions 17 to 20.
7. **Review, then go live, then monitor.** A summary of a 2021 interview with Russell Korgaonkar, chief investment officer of Man AHL, describes peer review as challenge rather than compliance. It also describes judging research by its live results. Sessions 31 to 33 run that process on the workshop's own candidates.

Two points recur in almost every source. Overfitting and the number of trials are the main way strategies fail. And data work, not modeling, takes most of the time.

## Install the tools

1. Install Python 3.13 from [python.org](https://www.python.org/downloads/). Do not take the newest version by default: the workshop's pinned libraries install on Python 3.12, 3.13 and 3.14, and vectorbt has no build for 3.15 yet. On Windows, select **Add python.exe to PATH** during installation.
1. Install Git from [git-scm.com](https://git-scm.com/downloads).
1. Install [Visual Studio Code](https://code.visualstudio.com/) and two of its extensions, both published by Microsoft: **Python**, and **Jupyter**, which adds the **Run Cell** buttons.
1. Open a terminal. In Visual Studio Code, click **Terminal** > **New Terminal**.
1. Check both installations:

    ```bash
    python3 --version
    git --version
    ```

    On Windows, type `python` instead of `python3`. The Python version must be 3.12, 3.13 or 3.14.

1. Tell Git who you are. It records a name and an email address with every commit, and refuses to commit without them:

    ```bash
    git config --global user.name "Your Name"
    git config --global user.email "you@example.com"
    ```

## Create the project

The workshop's reference code is in the library repository, in `books/proof-of-edge/lab`. You copy its structure, keep its tests, and remove the finished modules so that you write them yourself.

1. Clone the repository and copy the lab folder:

    ```bash
    git clone https://github.com/Elkhanany/library.git
    cp -r library/books/proof-of-edge/lab my-edge
    cd my-edge
    ```

    On Windows PowerShell, use `Copy-Item -Recurse library\books\proof-of-edge\lab my-edge` for the copy.

1. Remove the finished modules, but keep `edgelab/__init__.py`:

    ```bash
    find edgelab -name "*.py" ! -name "__init__.py" -delete
    ```

    On Windows PowerShell, run `Get-ChildItem edgelab\*.py -Exclude __init__.py | Remove-Item` instead.

1. Make the folder a Git repository and record the starting point:

    ```bash
    git init
    git add .
    git commit -m "Start the workshop project"
    ```

The tests stay. They are the specification you build against: each session's module is finished when its tests pass.

## Install the libraries

Install the libraries in a virtual environment, a folder that holds this project's packages and nothing else. A separate environment per project keeps one project's upgrades from breaking another.

1. Create and activate the environment.

    On macOS or Linux:

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

    On Windows PowerShell:

    ```bash
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    ```

    If PowerShell refuses to run the script because running scripts is disabled, allow scripts that you create yourself, then activate again:

    ```bash
    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
    ```

    The terminal prompt now starts with `(.venv)`.

1. Install the project and its development tools:

    ```bash
    pip install -e ".[dev]" -c constraints.txt
    ```

    The `-c constraints.txt` option installs the exact versions every quoted output in this workshop was produced with. Module I uses pandas, NumPy, SciPy, statsmodels, arch, yfinance, pandas-datareader and Matplotlib. Later modules add edgartools, alphalens, linearmodels, TA-Lib, pykalman, exchange-calendars, vectorbt with its compiler numba, backtesting.py, scikit-learn and skfolio. The tools are pytest, JupyterLab and Jupytext. The download is large, and the first installation can take 10 minutes or more. The `-e` flag installs `edgelab` in editable mode, so your changes take effect without reinstalling.

1. Check that the main libraries import:

    ```bash
    python -c "import pandas, statsmodels, arch, yfinance; print('ready')"
    ```

    The output is `ready`.

## Run the tests

Run the test suite:

```bash
pytest
```

Every test file fails to load, with errors similar to the following:

```
ERROR tests/test_ledger.py - ModuleNotFoundError: No module named 'edgelab.ledger'
ERROR tests/test_simulate.py - ModuleNotFoundError: No module named 'edgelab.simulate'
```

That is the expected starting state. The tests describe modules that do not exist yet. In Session 1 you write `data`, `ledger` and `returns`, and `tests/test_ledger.py` passes. Each later session makes its own test file pass, until every test passes.

Read one test before you continue. Open `tests/test_ledger.py` and find `test_cannot_overspend`. It deposits $100, tries to buy one $300 share, and requires the ledger to refuse. A test states one behavior, in code, so that nobody has to remember it.

## Open a notebook

The notebooks are Python files with cells marked `# %%`. Visual Studio Code runs them cell by cell without conversion.

1. Open `notebooks/s01_open_the_account.py`.
1. Above the first cell, click **Run Cell**.
1. If Visual Studio Code asks for a kernel, select the `.venv` environment.

A cell can run with `notebooks/` as its working folder. That does not matter: `edgelab` finds the project's `data/cache` folder from its own location, so every notebook shares one cache.

The first cell fails with `ModuleNotFoundError` until you write `edgelab/data.py` in Session 1.

To work in Jupyter instead, convert the notebooks:

```bash
jupytext --to notebook notebooks/*.py
jupyter lab
```

## Start a research journal

Research teams keep a record of every question, test and decision, including the ones that failed. The record is what lets you count your trials honestly in Session 12, and what lets someone else review your work in Session 31.

1. Create a folder named `research` and a file in it named `journal.md`.
1. Add the first entry:

    ```markdown
    ## Session 0

    - Question: What does a $100,000 S&P 500 position earn and risk, 2015 to 2025?
    - Written before testing: I expect about 10% a year with a worst fall of about 30%.
    - Decision: Open the account in Session 1 and measure it.
    ```

1. Commit it:

    ```bash
    git add research
    git commit -m "Start the research journal"
    ```

Every session ends with a commit that includes `research`, so the journal's history is part of the project's history. The registry of trials that Session 12 adds lives in the same folder, for the same reason.

Write the expectation before you run the test, every time. Comparing what you expected with what you found is how you learn how optimistic your own guesses are. The same interview summary describes Man AHL asking researchers to predict the live Sharpe ratio of their signals, for the same reason.

## Sources

Each talk was found on YouTube and its address confirmed. The note says how its content was checked, so you know how much weight to put on it. Watch the talk before you quote it.

| Speaker | Talk | How the content was checked |
|---|---|---|
| In Young Cho and Ron Minsky, Jane Street | [Finding Signal in the Noise: Machine Learning and the Markets](https://www.youtube.com/watch?v=g7dUgMneyEI) (2025) | Full transcript |
| Campbell Harvey | [The Risks of Historical Backtests](https://www.youtube.com/watch?v=B05Hs2pAAfE) (2015) | The papers the talk is built on |
| Marcos López de Prado | [The 7 Reasons Most Machine Learning Funds Fail](https://www.youtube.com/watch?v=BRUlSm4gdQ4) (2018) | The slides and paper the talk is built on |
| Russell Korgaonkar, Man AHL | [Optimizing the Research Process](https://www.youtube.com/watch?v=05lb_Un2QsI) (2021) | A third-party summary of the transcript |
| Ernest Chan | [Financial Machine Learning: A Practitioner's Perspective](https://www.youtube.com/watch?v=BhaJVZNpL4M) | A third-party summary of the transcript |
| Robert Carver | [Trading Strategies That Are Designed Not Fitted](https://www.youtube.com/watch?v=s2NSlxHq6Bc) (2017) | Title and description only |
| Quantopian Lecture Series | [p-Hacking and Multiple Comparisons Bias](https://www.youtube.com/watch?v=YiDfbYtgUPc) and [Overfitting](https://www.youtube.com/watch?v=KNCgvjyKrcw) | Title and description only |
| Patrick Boyle | [What is a Quant Trader?](https://www.youtube.com/watch?v=EBZVtDZw9ug) | A third-party summary of the transcript |

The workshop plan lists the full set of 21 talks and the session each one supports.

## Check your understanding

1. Why does the workshop keep logic in `edgelab` and keep notebooks thin?

    <details><summary>Answer</summary>

    Notebook cells can run in any order and leave a state nobody can reproduce. Code in a module can be tested, and the tests run the same way every time.

    </details>

1. Every test fails when you first run `pytest`. What does that tell you?

    <details><summary>Answer</summary>

    That the modules the tests describe do not exist yet. The tests are the specification. Each session makes its own test file pass.

    </details>

1. Why write down what you expect before you run a test?

    <details><summary>Answer</summary>

    So that you can compare your expectation with the result, and learn how optimistic your guesses are. It also stops you from explaining the result after the fact as if you had expected it.

    </details>

## Summary

- Each session runs the same loop: question, model, library, verification, confirmation, decision.
- Logic lives in tested modules. Notebooks stay thin.
- The tests are the specification. They fail now and pass as you build.
- Write your expectation before every test, and record every decision in the journal.

## Next session

In Session 1, you open the account: $100,000 in SPY on January 2, 2015. You write the data loader, the ledger and the return functions, and check your ledger against Yahoo's adjusted prices.
