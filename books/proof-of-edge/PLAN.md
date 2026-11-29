# Proof of Edge: workshop plan

A hands-on workshop in quantitative trading. Participants write Python, use the standard open-source libraries, test their code, and decide what a real $100,000 portfolio should hold. It is built for a reader with strong mathematics, working knowledge of options and risk premiums, and no programming experience.

This file is the plan of record. Sessions 0 to 9 are drafted in `chapters/`, with their code in `lab/`. The rest are specified here and drafted next.

## What the workshop is

- **A workshop, not a book.** Every session is a procedure: write a module, run its tests, run a notebook on real data, read the result, record a decision.
- **Libraries, not reinvented wheels.** Each model runs in the library professionals use. The workshop adds only what no library provides, and says so.
- **Confirming edge is the core.** A full module on validation comes before sizing or optimization.
- **One running portfolio.** $100,000 in SPY from January 2, 2015, with a full ledger. Six candidates try to earn a place. At least one is expected to fail, and the data decide.
- **Every number comes from a run.** The outputs quoted in each session were produced by the notebooks in `lab/notebooks`, on the fixed window of 2015 to 2025.

## How each session runs

Every session follows the research loop from Session 0: question, model, library, verify the library, confirm the edge, decide. Every session ends with a commit and a journal entry.

| Part of a session | What it contains |
|---|---|
| Objectives and before you begin | What you build, what you need, how long it takes |
| The idea | The model, derived, with every symbol defined |
| Write the module | The code in full, explained, added to `edgelab` |
| Run the tests | The tests are the specification; one known-answer test is read closely |
| Run the notebook | Real data, with the output shown |
| Read the result | What the numbers mean for the account |
| Exercises | Three or four, each changing one assumption |
| Commit, summary, next session | A Git commit and a journal entry |

## How professional quants work, and where the workshop teaches it

A literature search of practitioner talks on YouTube produced 21 confirmed videos. Twelve workflow stages recur across them. The second column says where the workshop covers each.

| Stage practitioners describe | Sessions |
|---|---|
| Start from a concrete question or hypothesis | 0, every session's opening |
| Choose and budget the project against its cost and decay | 29 |
| Get and clean the data, point in time | 1, 10 |
| Decide sampling, labels and features | 8, 26 |
| Fit the simplest model first | 3, 25 |
| Backtest while counting every trial | 4, 11, 12, 13 |
| Peer review, with a written prediction of live performance | 14, 29 |
| Turn forecasts into positions and a portfolio | 15, 17, 18, 19 |
| Risk: factor and idiosyncratic attribution, tails | 16, 17, 28 |
| Productionize and execute | 11, 30 |
| Monitor live results and decay | 30 |
| Retire or change a strategy without sunk-cost bias | 30 |

The search also found gaps in the first curriculum. Each is now a session or part of one:

- **Point-in-time data engineering** (corporate actions, ticker changes, delisted stocks, restated fundamentals, cross-checking vendors): Session 10.
- **A trial registry** that logs every backtest, so the number of trials and the spread of their Sharpe ratios feed the deflated Sharpe ratio: Session 12.
- **From forecast to position** (forecast scaling, volatility targeting, continuous positions, costs as a design limit): Session 15.
- **Factor risk models and P&L attribution**, and orthogonalizing a new signal against existing ones: Session 17.
- **Labels, bars and meta-labeling** (triple-barrier labels, sample uniqueness, fractional differentiation): Session 26.
- **Error bars on backtests** (seed reruns, bootstraps, tests on shuffled data): Sessions 2, 4 and 14.
- **Research governance** (written predictions of live results, adversarial review, kill rules that ignore sunk cost): Sessions 29 and 30.
- **Notebook-to-module discipline:** the structure of the whole workshop, from Session 0.

## The running portfolio

| Candidate | Hypothesis | Built in | Verdict in |
|---|---|---|---|
| Starting position | $100,000 in SPY earns the equity premium | 1 | (benchmark) |
| A. Quality tilt | Profitable, conservatively financed companies earn more than their factor exposures explain | 7 | 13 |
| B. Trend sleeve | Time-series momentum across liquid ETFs earns a premium and helps in long sell-offs | 8 | 13 |
| C. Short-term reversal | Last week's losers bounce. Planned as the lesson on costs; the data decide | 8 | 8: rejected |
| D. LLY–NVO pair | The spread between the two companies is cointegrated and reverts | 9 | 9: rejected |
| E. Short-volatility overlay | Implied volatility on S&P 500 options exceeds what is later realized | 23 | 23 |
| F. Protection overlay | A put spread or collar raises long-run growth by cutting deep drawdowns | 28 | 28 |

The ledger keeps four numbers apart for every line: capital used, notional, collateral and market exposure. They are equal for shares and come apart for options in Session 22.

### Where the candidates stand after Module II

| Candidate | Result, 2015 to 2025 | Status |
|---|---|---|
| A. Quality tilt | 14.65% a year against SPY's 13.42%, correlation 0.973. CAPM alpha 1.55% (t = 1.28); five-factor alpha 0.23%. | To Session 13 |
| B. Trend sleeve | 0.78% a year over cash, Sharpe 0.16, correlation with SPY 0.06; gained in two of SPY's six worst months. | To Session 13, on its diversification case |
| C. Short-term reversal | −1.62% a year before costs, turnover 274% of capital a week. | Rejected in Session 8 |
| D. LLY–NVO pair | No cointegration in any window: Engle–Granger p = 0.98, 0.94, 0.99; spread half-life 2,209 days. | Rejected in Session 9 |

A candidate whose premise fails, or that loses before costs, does not go to validation. Validation can only take an edge away.

## Sessions

Each entry gives the question, what you build, the libraries, the known-answer test, and the practitioner sources that support it. Source numbers refer to the video list at the end.

### Module 0: Setup

**Session 0. Set up the lab and see how quants work.** *Drafted.*
Build: the `my-edge` project, a virtual environment, the test suite, a research journal. Sources: 1, 3, 4, 12, 13.

### Module I: What you already own

**Session 1. Open the account.** *Drafted.*
Question: what did $100,000 in SPY earn and risk, 2015 to 2025? Build: `data`, `ledger`, `returns`. Libraries: yfinance, pandas, SciPy. Check: a fractional-share ledger matches Yahoo's adjusted close within a tolerance set in advance; time-weighted return equals total return with one deposit.

**Session 2. Compounding, distributions and path dependence.** *Drafted.*
Question: what does the account risk beyond its average? Build: `simulate`. Libraries: arch (stationary bootstrap), SciPy. Check: simulated GBM growth matches μ − σ²/2. Source: 8.

**Session 3. Beta, factors and alpha.** *Drafted.*
Question: is beating SPY skill, or exposure you could buy? Build: `factors`. Libraries: statsmodels (OLS with Newey–West errors), pandas-datareader. Check: SPY's market beta near 1 with no alpha; a synthetic series recovers its planted alpha. Includes Treynor–Mazuy on the Cboe PutWrite index. Source: 15.

**Session 4. Edge, expectancy and uncertainty.** *Drafted.*
Question: how much evidence would a candidate need? Build: `stats`. Libraries: arch (bootstrap), SciPy. Check: a coverage test of the Sharpe standard error. Sources: 3, 4.

### Module II: Where hypotheses come from

**Session 5. Read a business through its filings.** *Drafted.*
Question: how does Eli Lilly turn revenue into cash for shareholders? Build: `fundamentals`. Libraries: edgartools (SEC XBRL filings; EDGAR requires a declared identity in the request header). Check: the balance sheet balances and the cash-flow statement reconciles to the change in cash, from the filed numbers.

**Session 6. Discounting and the expectations in a price.** *Drafted.*
Question: what growth does Lilly's price assume? Build: `valuation` (DCF, Gordon growth, two-stage model, reverse DCF). Libraries: SciPy (root finding). Check: a two-stage model with equal growth rates equals the Gordon formula. The valuation date is the 10-K's filing date, and the beta uses only returns before it. Source: 17.

**Session 7. Fundamental factors.** *Drafted.*
Question: does a rule that selects profitable, conservative companies add anything? Build: `factor_research`. Libraries: alphalens-reloaded (information coefficient, quantile returns), linearmodels (Fama–MacBeth). Check: alphalens recovers a planted information coefficient. Data: yfinance has no point-in-time fundamentals, so Candidate A is tested on the French library's survivorship-free sorted portfolios. Candidate A. Source: 17.

**Session 8. Technical signals as time-series features.** *Drafted.*
Question: do past prices improve a forecast at any horizon? Build: `signals` (moving averages as linear filters, variance-ratio tests, time-series momentum, short-term reversal). Libraries: TA-Lib, arch (`VarianceRatio`), statsmodels. Check: a moving average's lag on a known sine wave. Candidates B and C; C is rejected here. Sources: 10, 11.

**Session 9. Cointegration and pairs.** *Drafted.*
Question: do Lilly and Novo Nordisk move together closely enough to trade the gap? Build: `pairs` (Engle–Granger, Johansen, Ornstein–Uhlenbeck half-life, Kalman hedge ratio). Libraries: statsmodels, pykalman. Check: a simulated cointegrated pair is detected and a random-walk pair is not. Candidate D, rejected here. Source: 9.

### Module III: Confirming an edge

**Session 10. Point-in-time data engineering.**
Question: did the data exist on the day the backtest used it? Build: `pit` (survivorship experiment, corporate actions, ticker changes, restatements, a two-vendor cross-check, trading calendars). Libraries: exchange-calendars, pandas. Check: a backtest on today's index members against one on the members of each past date. Data decision: a survivorship-free source (CRSP through WRDS, or Norgate). Sources: 8, 12, 19.

**Session 11. Execution, costs, capacity and realistic backtests.**
Question: does the edge survive trading it? Build: `backtest` (cost model with spread, slippage and square-root impact; capacity against average daily volume; break-even cost). Libraries: vectorbt for fast sweeps, zipline-reloaded or NautilusTrader for event-driven checks. Check: the vectorized and event-driven engines agree on a simple rule within a stated tolerance. Sources: 6, 18.

**Session 12. The trial registry and multiple testing.**
Question: after counting every trial, is anything left? Build: `registry`, which logs every backtest with its parameters and result, and `deflated_sharpe`. Libraries: arch (`SPA`, `StepM`, `MCS`). Check: 50 noise strategies give large SPA p-values. Prototype figure: the strategy search. Sources: 1, 2, 3, 4.

**Session 13. Walk-forward testing, purged cross-validation and Bayesian updating.**
Question: does the edge hold on data the research never saw? Build: `validation`. Libraries: skfolio (`WalkForward`, `CombinatorialPurgedCV`), SciPy (beta-binomial and normal shrinkage). Check: purged folds share no overlapping labels. Verdicts for Candidates A and B. Sources: 1, 2.

**Session 14. Auditing a quant repository.**
Question: should you trust a strategy you found on GitHub? Build: an audit checklist and a reproduction script: data provenance, timestamps, fills, costs, parameter count, out-of-sample discipline, tests, maintenance and licence. Check: the strategy run on shuffled returns earns nothing; reruns with new seeds give error bars. Sources: 8, 19.

### Module IV: From forecast to portfolio

**Session 15. From forecast to position.**
Question: how big should each position be, given a forecast? Build: `positions` (forecast scaling, volatility targeting, continuous positions, buffering to cut turnover). Check: a volatility-targeted position realizes close to its target on simulated data. Sources: 5, 6, 7, 12.

**Session 16. Sharpe, tails and drawdowns.**
Question: what does each candidate's return distribution hide? Build: additions to `stats` (Lo's autocorrelation-adjusted Sharpe, expected shortfall, drawdown distributions). Libraries: quantstats, empyrical-reloaded. Check: √T scaling holds on simulated independent returns and fails on autocorrelated ones.

**Session 17. Covariance, risk models and attribution.**
Question: what does each addition contribute to total risk? Build: `risk` (EWMA, GARCH, Ledoit–Wolf, factor and idiosyncratic P&L split, orthogonalizing a new signal against existing ones). Libraries: arch, skfolio. Check: GARCH persistence below 1 and long-run variance near the sample variance. Library card: GARCH. Source: 15.

**Session 18. Allocation and constrained optimization.**
Question: how should the survivors and cash be combined? Build: the first combined portfolio. Libraries: skfolio, Riskfolio-Lib, PyPortfolioOpt, cvxpy. Check: risk contributions sum to total risk. Source: 11.

**Session 19. Kelly, leverage and estimation error.**
Question: how much exposure does uncertain evidence justify? Build: `sizing` (exact discrete Kelly against the quadratic approximation, estimated against actual edge, many-asset Kelly, fractional Kelly). Libraries: SciPy, cvxpy. Check: the closed forms for p = 0.55 and b = 1.2 (half Kelly 0.013710, full 0.018274, twice −0.000991). Prototype figure: Kelly under estimation error. Source: 20.

### Module V: Options as dynamic exposures

**Session 20. Replication, and pricing against forecasting.**
Question: what does an option price say about probability, and what does it not? Build: `options` (binomial tree, risk-neutral density by Breeden–Litzenberger). Libraries: QuantLib. Check: a many-step tree converges to Black–Scholes. Prototype figure: the readout calculator.

**Session 21. Black–Scholes, implied volatility and the Greeks.**
Build: Greeks as Taylor coefficients and a P&L explain. Libraries: py-vollib (Let's Be Rational implied volatility), QuantLib. Check: implied volatility round-trips through the price to machine precision.

**Session 22. Delta hedging and the self-financing ledger.**
Build: options in the ledger, with capital, notional, collateral and exposure kept apart, and a step-through hedge. Check: with daily hedging and constant volatility, the average P&L approaches C(σ implied) − C(σ realized). Prototype figure: what delta hedging leaves behind.

**Session 23. Gamma, theta, realized volatility and the VRP.**
Build: gamma–theta attribution and realized-volatility estimators (Parkinson, Garman–Klass, Yang–Zhang). Candidate E, with its Reg T collateral in the ledger. Data decision: historical option chains are paid data.

**Session 24. Volatility surfaces, stochastic volatility and dealer mechanics.**
Build: an SVI fit and a Heston calibration. Libraries: QuantLib, SciPy. Check: Heston with near-zero volatility of volatility prices close to Black–Scholes. Library card: Heston. Dealer gamma is treated as a conditional mechanism and linked to *The Other End of the Trade*.

### Module VI: Machine learning, carefully

**Session 25. From regression to regularization and trees.**
Build: ridge, lasso and gradient-boosted models with purged cross-validation, leakage checks and seed error bars. Libraries: scikit-learn, LightGBM. Check: a planted leak inflates in-sample accuracy and disappears under purging. Sources: 8, 12, 15.

**Session 26. Labels, bars and meta-labeling.**
Build: triple-barrier labels, sample-uniqueness weights, fractional differentiation, dollar bars and a meta-labeling model that sizes a primary signal. The reference library for these, mlfinlab, is now commercial, so `edgelab` implements them and tests them against the published definitions. Sources: 1, 2, 8, 21.

### Module VII: Running it

**Session 27. Regimes and combining horizons.**
Build: a Markov-switching regression and a combination of strategies across horizons by turnover and capacity. Libraries: statsmodels (`MarkovRegression`).

**Session 28. Hedging, liquidity and stress testing.**
Build: historical replays of 2008, February 2018, March 2020 and 2022; liquidity horizons; factor stresses. Candidate F. Source: 18.

**Session 29. Review and assembly.**
Build: one dossier per candidate, a written prediction of each survivor's live Sharpe ratio, an adversarial review by a partner using the Session 14 checklist, and the final portfolio against the ETF with uncertainty bands. Sources: 10, 13.

**Session 30. Production and live monitoring.**
Build: paper trading through a broker's API, a scheduled daily job, live-to-backtest reconciliation (implementation shortfall), sequential stopping rules, decay tracking, and a retirement rule that ignores sunk cost. Sources: 6, 12, 13, 16, 18.

## Interactive figures

The curriculum page prototyped five figures. Each belongs to a session:

| Figure | Session |
|---|---|
| How long to prove alpha | 4 |
| The strategy search | 12 |
| Kelly under estimation error | 19 |
| The readout calculator | 20 |
| What delta hedging leaves behind | 22 |

Each session's figure lets a participant change one assumption and see the result before running the real-data notebook.

## Data

| Data | Source | Cost | Sessions |
|---|---|---|---|
| Daily prices and dividends | Yahoo Finance through yfinance | Free; unofficial, no delisted stocks | 1 to 4, 8, 9 |
| Factor returns, risk-free rate, sorted portfolios | Kenneth R. French Data Library | Free | 3, 4, 7 |
| Company filings | SEC EDGAR through edgartools | Free | 5, 6 |
| Survivorship-free equities | CRSP through WRDS, or Norgate | Paid | 10 to 13 |
| Historical option chains | Cboe DataShop, ORATS or OptionMetrics | Paid | 23, 24 |

## Practitioner sources

How each was checked: **T** full transcript; **P** the papers or slides the talk is built on; **S** a third-party summary of the transcript; **D** title and description only. Claims from S and D sources are not attributed to the speaker in the sessions without that qualification.

| # | Speaker | Talk | Check |
|---|---|---|---|
| 1 | Marcos López de Prado | [The 7 Reasons Most Machine Learning Funds Fail](https://www.youtube.com/watch?v=BRUlSm4gdQ4) (2018) | P |
| 2 | Marcos López de Prado | [Advances in Financial Machine Learning, live interview](https://www.youtube.com/watch?v=FJYgrkVbpEE) | S |
| 3 | Campbell Harvey | [The Risks of Historical Backtests](https://www.youtube.com/watch?v=B05Hs2pAAfE) (2015) | P |
| 4 | Quantopian Lecture Series | [p-Hacking and Multiple Comparisons Bias](https://www.youtube.com/watch?v=YiDfbYtgUPc); [Overfitting](https://www.youtube.com/watch?v=KNCgvjyKrcw) | D |
| 5 | Robert Carver | [Trading Strategies That Are Designed Not Fitted](https://www.youtube.com/watch?v=s2NSlxHq6Bc) (2017) | D |
| 6 | Robert Carver | [Odds on Open interview](https://www.youtube.com/watch?v=y39Zf3GPpxE) | D |
| 7 | Robert Carver | [Simplicity in Systematic Trading](https://www.youtube.com/watch?v=klwnw3iSRuM) | D |
| 8 | Ernest Chan | [Financial Machine Learning: A Practitioner's Perspective](https://www.youtube.com/watch?v=BhaJVZNpL4M) | S |
| 9 | Ernest Chan | [Mean Reversion Strategy: Cointegration, Stationarity and Bollinger Bands](https://www.youtube.com/watch?v=mopIwlSqkc0) | D |
| 10 | Andreas Clenow | [From Trading Strategy to Becoming an Industry Professional](https://www.youtube.com/watch?v=PByi69nbun0) (2017) | D |
| 11 | Andreas Clenow | [The Meb Faber Show #188](https://www.youtube.com/watch?v=CQC_GGLtfXo) (2019) | D |
| 12 | In Young Cho and Ron Minsky, Jane Street | [Finding Signal in the Noise](https://www.youtube.com/watch?v=g7dUgMneyEI) (2025) | T |
| 13 | Russell Korgaonkar, Man AHL | [Optimizing the Research Process](https://www.youtube.com/watch?v=05lb_Un2QsI) (2021) | S |
| 14 | Lorenzo Greco, Man Group | [Twenty Thousand Tasks Under the Queue](https://www.youtube.com/watch?v=WZqu4npOW6I) | D |
| 15 | Giuseppe Paleologo | [Multi-Manager Hedge Funds and Thinking Deeply About Simple Things](https://www.youtube.com/watch?v=yxqTervPZe8) | S |
| 16 | Hudson River Trading | [Excelling in Quantitative Trading as an Algorithm Developer](https://www.youtube.com/watch?v=DNZHYOu1_i4) | D |
| 17 | Cliff Asness | [Cliff Asness on Quant Value Investing](https://www.youtube.com/watch?v=2Nt6HsqG_fk) (2023) | Partial transcript |
| 18 | Patrick Boyle | [What is a Quant Trader?](https://www.youtube.com/watch?v=EBZVtDZw9ug) | S |
| 19 | Jared Broad, QuantConnect | [QuantConnect CEO and the Open-Source Quant Trading Stack](https://www.youtube.com/watch?v=QJrVwSn4rE0) | D |
| 20 | Roman Paolucci, Quant Guild | [How to Trade with the Kelly Criterion](https://www.youtube.com/watch?v=7tvW3NvRnPk) | D |
| 21 | Hudson & Thames | [Meta-Labeling: Solving for Non Stationarity and Position Sizing](https://www.youtube.com/watch?v=WbgglcXfEzA) | D |

Robert Carver's specific forecast-scaling conventions come from his books, not from these videos. Session 15 cites the books.

## Open decisions

1. A survivorship-free equity dataset for Module III: CRSP through WRDS, or Norgate.
2. Historical option chains for Sessions 23 and 24, or a design that uses the Cboe benchmark indexes and simulated chains instead.
3. Whether to publish the workshop on the library site. That needs a `book.json`, a curriculum and a renderer for the session markdown, as `tools/spx.py` does for the trading book.
