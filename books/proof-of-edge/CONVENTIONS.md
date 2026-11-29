# How this workshop is written

## The reader

The reader has strong mathematics, trades options, and understands the equity and variance risk premiums. They have not programmed before and are new to fundamentals, technical analysis, and the vocabulary of alpha, beta, Sharpe and Kelly. They build real tools, so the workshop teaches real code.

## Voice and style

The Google developer documentation style guide is the base layer. The library's house style (`.claude/skills/house-style/SKILL.md`) governs on top of it. For this workshop:

- **Second person and the imperative.** "Run the tests." "You build the ledger." This workshop walks the reader through tasks, so the house default of third person does not apply. It is the same exception as *The Other End of the Trade*.
- **American spelling.** The subject is US markets and the guide asks for it, as in *The Other End of the Trade*.
- **No contractions, no em dashes, no Latin abbreviations.** Use a colon, a comma, parentheses or a full stop instead of a dash.
- **One idea per sentence.** Do not chain independent clauses. Procedures run shorter than narrative prose, so a mean below the house target of 15 to 18 words is expected in the steps.
- **Sentence-case headings, with no full stop.**
- **Present tense, active voice.**
- **Say what a number is a number of.** "A Sharpe ratio of 0.69 over 11 years", not "0.69".
- **Keep every hedge.** A claim from a summary of a talk says so. A result from synthetic data says so.

## The shape of a session

1. Title: `Session N: Title`, then one or two paragraphs on what you build and why, ending with the question for the account in italics.
2. **Objectives**, as a list.
3. **Before you begin**: the previous session, the time, the files you create, the notebook.
4. The idea, with its mathematics.
5. Sections that each write part of a module, test it, and run a notebook step, with the output shown as "The output is similar to the following".
6. What the result means for the account.
7. **Exercises**, each changing one assumption.
8. **Commit your work**, with the Git command: `git add edgelab tests notebooks research`. The `research` folder holds the journal, the candidates and the trial registry, so it is committed every time.
9. **Check your understanding**: three questions, each with its answer inside a `<details>` element so it stays hidden until opened.
10. **Summary**, as a list of findings with their numbers.
11. **Module checkpoint**, in the last session of a module only.
12. **Next session**.

The first session of each module opens with a short section stating the module's goal and what you can do by its end, matching `PLAN.md`. Where a prediction teaches, a step asks for one in the journal before the run.

## Code

- **Logic lives in `edgelab`, notebooks stay thin.** A notebook loads data, calls `edgelab` and prints results.
- **Use the standard library for the job.** Write code only for what no maintained library provides, and say why in the docstring.
- **Every module has known-answer tests** that need no network. At least one test per session is explained in the guide.
- **Convert unfamiliar types at the boundary.** For example, the French library's PeriodIndex becomes a DatetimeIndex inside `load_factors`, once.
- **Cache downloads.** Every run after the first reads the same files.
- **Fixed window.** `edgelab.START` and `edgelab.END` define 2015 to 2025 for every quoted number.
- **Quote only real output.** Every output block in a guide comes from running the notebook. Rerun after any change, and update the guide if a number moves.
- **When a test finds a bug, keep the story.** Session 2's block-length guard, Session 3's date conversion and Session 8's excess-return fix all came from failures, and the guides say so.
- **Name the file before every module listing.** The sentence before a listing says which file it goes in, such as "Add the function to `edgelab/signals.py`:". `tools/checkguides.py` builds a participant's project from those sentences.
- **Pin versions and freeze public data.** `lab/constraints.txt` records the versions every output was produced with; `lab/snapshots/` holds public data that changes over time, with its source and licence.
- **Respect the date of every input.** A valuation or backtest on a date uses only data public by that date. Session 6 values Lilly on the 10-K's filing date with a beta estimated from earlier returns, and dates each earnings release by the minute EDGAR accepted it.
- **Benchmark against the passive version, not only cash.** A candidate's edge is what it adds over holding the same assets without its signal. Candidate B is judged against the same five ETFs held long with the same volatility scaling.
- **Keep the sealed data sealed.** Prices after `edgelab.END` are held back for one final test in Session 31. `data.load_prices` refuses them until then.
