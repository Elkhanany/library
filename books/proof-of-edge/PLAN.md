# Proof of Edge: workshop plan

A hands-on workshop in quantitative trading. Participants write Python on the standard open-source libraries, test every module they build, and decide what a real $100,000 portfolio should hold. It is built for a reader with strong mathematics, working knowledge of options and risk premiums, and no programming experience.

This file is the plan of record. Modules 0 to III, Sessions 0 to 14, are drafted in `chapters/`, with their code in `lab/`. Modules IV to VII, Sessions 15 to 33, are specified here and drafted next.

## What you build by the end

Every participant finishes with three things:

1. **A tested research package**, `edgelab`, of about 20 modules. Each wraps a standard library, adds only what the library lacks, and has known-answer tests that run without a network.
2. **A Portfolio Decision Dossier** for the $100,000 account:
    - the hypotheses, pre-registered in Git before Module III;
    - the trial registry, with deflated Sharpe ratios and the probability of backtest overfitting;
    - a decision memo, drafted for feedback and then finalized, covering holdings, sizing, a return range with its uncertainty, value at risk and expected shortfall, stress tests, any option overlay's Greeks, and kill criteria;
    - a comparison with three simple alternatives: hold SPY, hold the equal-weight S&P 500, and hold SPY at a target volatility.
3. **A paper-trading record of at least four weeks**, from a scheduled job trading through a broker's paper API. It includes daily reconciliation of the broker's positions and cash against the ledger, slippage against the arrival price, alarms declared in advance, a peer audit, and a retrospective ending in a written go or no-go decision for real money.

"Hold SPY" is a passing outcome. The dossier is judged on whether its decisions follow from its evidence, not on whether it beat the market.

## What makes this workshop different

A survey of 18 courses (listed at the end) found what they do well and where learners struggle. The workshop is designed against both.

**Where it already goes further.** No surveyed course teaches these:

- a trial registry with SPA, StepM and PBO;
- auditing a public strategy repository;
- reading SEC filings as data, and the reverse DCF;
- HAC inference in factor regressions;
- a self-financing delta-hedge ledger tied to the variance risk premium.

**What learners complain about elsewhere, and the answer here:**

| Complaint in other courses | This workshop |
|---|---|
| Too fast, or uneven in pace | One idea per session section, each with a known-answer test before real data |
| Theory without code, or code without theory | Every model derived, then run in its library, then checked against the derivation |
| Toy data | Real data throughout, on a fixed window, with every quoted number reproducible |
| Code that stops working | Maintained libraries only, checked against PyPI; versions pinned in `lab/constraints.txt` |
| No capstone, or one that does not count | The Decision Dossier and the paper-trading record are the workshop's end point |
| No way to check understanding | A "Check your understanding" section in every session, with answers hidden until opened |

**How the sessions teach.** These techniques come from the learning-science research the survey cites:

- **Practice testing and spaced practice.** Each session ends with self-test questions. The ledger from Session 1 returns in every module, so earlier ideas are used again, not only reread.
- **Predict before you run.** Key steps ask for a prediction first, in the journal.
- **Worked examples that fade.** Modules I and II give every line of code. From Module IV, sessions give the design and the tests, and participants write more of the code themselves.
- **Machine feedback.** The tests are the specification. A planned instructor suite adds hidden checks: determinism, a shift test for look-ahead, and runtime limits.
- **Draft, then final.** The decision memo is drafted after Module IV for feedback only, then finalized in Module VII.

## How each session runs

Every session follows the research loop from Session 0: question, model, library, verify the library, confirm the edge, decide. Every session ends with a commit, a journal entry and a self-test.

| Part of a session | What it contains |
|---|---|
| Objectives and before you begin | What you build, what you need, how long it takes |
| The idea | The model, derived, with every symbol defined |
| Write the module | The code, explained, added to `edgelab`; the sentence before each listing names its file |
| Run the tests | The tests are the specification; one known-answer test is read closely |
| Run the notebook | Real data, with the output shown; a prediction first where it teaches |
| Read the result | What the numbers mean for the account |
| Exercises | Three or four, each changing one assumption |
| Commit, check your understanding, summary, next session | A Git commit, three self-test questions, the findings with their numbers |

## Modules

Each module has a goal, objectives you can check, what you build, and a checkpoint: a short project that closes the module.

### Module 0: Setup

**Goal.** Have a working research environment and know the workflow it serves.

**By the end you can:**

- create and activate a Python environment and install a project;
- run a test suite and read its failures;
- commit work with Git;
- place any session in the workflow professional quants describe.

**You build:** the `my-edge` project, its environment, and a research journal.

**Checkpoint:** the test suite runs and fails for the expected reason; the first journal entry is committed.

| Session | Title | Status |
|---|---|---|
| 0 | Set up the lab and see how quants work | Drafted |

### Module I: What you already own

**Goal.** Measure the $100,000 SPY position exactly: what it earned, what it risked, and how sure any estimate of it can be.

**By the end you can:**

- build a ledger that reconciles to a library's adjusted prices within a stated tolerance;
- explain the difference between arithmetic and compound returns, and compute the volatility drag;
- fit a factor regression with Newey–West errors, and say what its alpha is relative to;
- compute a Sharpe ratio's standard error, and the years needed to prove an alpha.

**You build:** `data`, `ledger`, `returns`, `simulate`, `factors`, `stats`.

**Checkpoint:** run the whole module on QQQ instead of SPY. Explain every number that differs, and whether QQQ's alpha against the five-factor model is distinguishable from zero.

| Session | Title | Status |
|---|---|---|
| 1 | Open the account | Drafted |
| 2 | Compounding, distributions and path dependence | Drafted |
| 3 | Beta, factors and alpha | Drafted |
| 4 | Edge, expectancy and uncertainty | Drafted |

### Module II: Where hypotheses come from

**Goal.** Turn ideas from accounts, prices and relationships between assets into stated, testable candidates.

**By the end you can:**

- read a company's statements from SEC filings and check that they tie together;
- value a company on its filing date, and solve for the growth its price requires;
- measure how fast a price absorbs news, with an event study timed by the filing's acceptance;
- test a fundamental factor on survivorship-free sorted portfolios;
- test technical signals as statistical features, with no look-ahead;
- test two prices for cointegration before trading their spread.

**You build:** `fundamentals`, `valuation`, `events`, `factor_research`, `signals`, `pairs`.

**Checkpoint:** write one new hypothesis of your own, in the form Module II uses: the hypothesis, the data that tests it, the benchmark, and the result that would reject it. Commit it before testing it.

| Session | Title | Status |
|---|---|---|
| 5 | Read a business through its filings | Drafted |
| 6 | Discounting and the expectations in a price, with an event study of earnings releases | Drafted |
| 7 | Fundamental factors | Drafted |
| 8 | Technical signals as time-series features | Drafted |
| 9 | Cointegration and pairs (the Kalman filter section is an optional deep dive) | Drafted |

### Module III: Confirming an edge

**Goal.** Decide which candidates are real, by tests that can fail, applied by a rule written before the results.

**By the end you can:**

- check data for missing sessions, split errors, reporting lags and survivorship;
- reconcile two backtest engines, charge realistic costs and estimate capacity;
- keep a trial registry, and use SPA, StepM, the deflated Sharpe ratio and PBO to judge a search;
- run walk-forward and combinatorial purged cross-validation, and update an estimate with a prior;
- judge a candidate against its passive version as well as cash, and compute how long a track record must be to prove it;
- seal the data after the study window, so one final test stays unseen;
- audit someone else's strategy with a checklist, a lag test and a shuffle test.

**You build:** `pit`, `costs`, `registry`, `validation`, `audit`.

**Checkpoint:** apply the Session 13 decision rule to your own Module II hypothesis, with every trial logged. Then audit a partner's result with the Session 14 checklist.

| Session | Title | Status |
|---|---|---|
| 10 | Point-in-time data and survivorship | Drafted |
| 11 | Execution, costs, capacity and realistic backtests | Drafted |
| 12 | The trial registry and multiple testing (can be taken in two sittings: registry and SPA, then the deflated Sharpe ratio and PBO) | Drafted |
| 13 | Out-of-sample tests, purged cross-validation and the verdicts | Drafted |
| 14 | Auditing a quant repository | Drafted |

### Module IV: From forecast to portfolio

**Goal.** Combine what survived into a portfolio, sized for evidence that may be wrong, with its risk measured.

**By the end you can:**

- build a Treasury yield curve, compute duration, and run the account's cash sleeve;
- turn a forecast into a position with volatility targeting and buffering;
- compute value at risk and expected shortfall, and backtest them with the Kupiec test;
- forecast volatility with EWMA and GARCH, estimate covariance robustly, and attribute risk to factors;
- build portfolios by mean–variance, Black–Litterman, risk parity and hierarchical risk parity, and compare their risk contributions;
- size exposure with fractional Kelly under estimation error, within margin rules.

**You build:** `rates`, `positions`, `risk`, `allocation`, `sizing`. **The draft decision memo** is written at the end of this module, for feedback only.

**Checkpoint:** the draft memo: SPY plus Candidate B, sized three ways, with VaR, expected shortfall and a stress test for each, compared with the three simple alternatives.

| Session | Title | Builds | Libraries | Known-answer check |
|---|---|---|---|---|
| 15 | Rates, discounting and the cash sleeve | `rates`: yield curve, discount factors, duration and convexity, T-bill sleeve | pandas-datareader (FRED), SciPy | A bond's price from its yield matches the discounted cash flows; duration predicts the price change for a small yield move |
| 16 | From forecast to position | `positions`: forecast scaling, EWMA volatility targeting, continuous positions, buffering | pandas, NumPy | A volatility-targeted position realizes close to its target on simulated data |
| 17 | Sharpe, tails, drawdowns, VaR and expected shortfall | additions to `stats` and `risk`: Lo's adjusted Sharpe, √T scaling test, historical and filtered VaR and ES, Kupiec backtest, drawdown distributions | empyrical-reloaded, arch | √T scaling holds on independent returns and fails on autocorrelated ones; VaR breaches on simulated normal data match their expected rate |
| 18 | Covariance, GARCH, risk models and attribution | `risk`: EWMA and GARCH/GJR forecasts, Ledoit–Wolf shrinkage, PCA factors, factor and idiosyncratic P&L split, orthogonalizing a new signal | arch, skfolio, scikit-learn | GARCH persistence below 1 and long-run variance near the sample variance; principal components reproduce the covariance matrix |
| 19 | Allocation and constrained optimization | `allocation`: the first combined portfolio; profitability as an exposure, not an edge | skfolio, PyPortfolioOpt, cvxpy | Risk contributions sum to total risk |
| 20 | Kelly, leverage, margin and regulation | `sizing`: exact discrete Kelly against the quadratic approximation, many-asset Kelly, fractional Kelly; Reg T against portfolio margin | SciPy, cvxpy | For p = 0.55 and b = 1.2, half Kelly 0.013710, full 0.018274, twice −0.000991 |

Sessions 15 to 20 are drafted. Riskfolio-Lib and quantstats were dropped: skfolio covers risk parity and hierarchical risk parity, and empyrical-reloaded covers the performance statistics, with fewer dependencies.

### Module V: Options as dynamic exposures

**Goal.** Take the options you already trade apart into the exposures and sources of P&L they add, and decide whether a short-volatility overlay belongs in the account.

**By the end you can:**

- price an option by replication on a binomial tree, including American early exercise around dividends;
- invert a price to implied volatility, and explain P&L as a Taylor expansion in the Greeks;
- run a self-financing delta hedge in the ledger, with options' four ledger numbers kept apart;
- attribute a hedged option's P&L to gamma and theta, and compare implied volatility with a GARCH forecast;
- fit a volatility surface and a Heston model, and read the VIX futures term structure.

**You build:** `options`, `hedging`, `surfaces`, and options in `ledger`.

**Checkpoint:** decide Candidate E, the short-volatility overlay, with its collateral in the ledger and its tail risk bootstrapped.

| Session | Title | Builds | Libraries | Known-answer check |
|---|---|---|---|---|
| 21 | Replication, binomial trees, American exercise, and pricing against forecasting | binomial tree, early exercise, risk-neutral density | QuantLib | A many-step tree converges to Black–Scholes; an American call on a non-dividend stock is never exercised early |
| 22 | Black–Scholes, implied volatility and the Greeks | Greeks as Taylor coefficients; P&L explain | py-vollib, QuantLib | Implied volatility round-trips through the price to machine precision |
| 23 | Delta hedging and the self-financing ledger | options in the ledger; step-through hedge | py-vollib | With daily hedging and constant volatility, average P&L approaches C(σ implied) − C(σ realized) |
| 24 | Gamma, theta, realized volatility and the VRP | realized-volatility estimators, GARCH against implied volatility, gamma–theta attribution; the earnings-day variance from Session 6 against the move options priced; Candidate E | arch, QuantLib | Each estimator recovers the volatility of simulated prices |
| 25 | Volatility surfaces and stochastic volatility | SVI fit, Heston calibration | QuantLib, SciPy | Heston with near-zero volatility of volatility prices close to Black–Scholes |
| 26 | Futures, the VIX term structure and dealer mechanics | basis, carry and roll; VIX futures curve; dealer gamma as a conditional mechanism, linked to *The Other End of the Trade* | pandas | A futures price equals spot plus carry minus dividends, within the data's rounding |

### Module VI: Machine learning, carefully

**Goal.** Use machine learning where it helps, with the leakage controls finance needs.

**By the end you can:**

- fit regularized regressions and tree ensembles with purged cross-validation;
- find and remove leakage;
- build triple-barrier labels and a meta-labeling model that sizes a primary signal.

**You build:** `ml`, `labels`.

**Checkpoint:** a meta-labeling model for Candidate B that either improves its out-of-sample Sharpe ratio after costs, or is rejected by the Session 13 rule.

| Session | Title | Libraries | Known-answer check |
|---|---|---|---|
| 27 | From regression to regularization and trees | scikit-learn, LightGBM | A planted leak inflates in-sample accuracy and disappears under purging |
| 28 | Labels, bars, meta-labeling and calibration | `edgelab` implementations (mlfinlab is now commercial), tested against the published definitions; Brier score and reliability curve, because a classifier's score is not a probability until it is calibrated | Triple-barrier labels on a simulated path match a hand count; a calibrated forecast's reliability curve lies on the diagonal |

Reinforcement learning, deep learning and language models are out of scope. Six surveyed courses teach reinforcement learning. A short note in Session 27 explains why this workshop does not: with this little data, the leakage and overfitting risks outweigh what they add.

### Module VII: Running it

**Goal.** Assemble the portfolio, review it, run it on paper, and decide whether to fund it.

**By the end you can:**

- stress a portfolio with historical replays and factor shocks;
- defend every decision in the dossier to a reviewer;
- run a scheduled job that trades through a broker's paper API;
- reconcile broker and ledger every day, measure slippage, and act on alarms set in advance;
- write a retrospective that compares paper results with the backtest, and a go or no-go decision.

**You build:** `stress`, `pipeline`, `reconcile`, `monitor`, and the final Decision Dossier.

**Checkpoint:** the capstone itself: the dossier, four or more weeks of paper trading, the peer audit and the go or no-go decision.

| Session | Title | What it adds |
|---|---|---|
| 29 | Regimes and combining horizons | Markov-switching regression (statsmodels); a regime model's weights checked for calibration before they size anything; combining strategies by turnover and capacity |
| 30 | Hedging, liquidity and stress testing | Historical replays of 2008, February 2018, March 2020 and 2022; liquidity horizons; Candidate F, the protection overlay |
| 31 | Review and assembly | The final memo; a written prediction of each holding's live Sharpe ratio; opening the sealed data once, to run the shortlist after 2025 under the Session 13 rule; a peer audit with the Session 14 checklist |
| 32 | Production I: the daily pipeline | A scheduled job: data refresh, signals, target portfolio, orders (market-on-close and limit) through a broker's paper API; one code path for backtest and live features, tested by replaying a past day; a guard that refuses to trade on stale data |
| 33 | Production II: reconciliation, monitoring and the decision | Daily broker-to-ledger reconciliation and a log of breaks; slippage against arrival price; drift alarms; sequential stopping rules; the minimum track record length from Session 13, which says what four weeks can and cannot show; the retrospective and the go or no-go decision |

## The running portfolio

$100,000 in SPY from January 2, 2015, with a full ledger. The ledger keeps four numbers apart for every line: capital used, notional, collateral and market exposure.

| Candidate | Hypothesis | Status | Evidence |
|---|---|---|---|
| A. Quality tilt | Profitable companies earn more than their factor exposures explain | **Rejected, Session 13** | Paper premium 1.38% a year over 1963 to 2012 (t = 2.10), in the sample the idea came from; the investable fund, QUAL, had alpha 0.14% (t = 0.14) over its life and a posterior probability of a positive edge of 0.55 |
| B. Trend sleeve | Time-series momentum across five ETFs beats its passive twin (the same ETFs, always long) and helps in sell-offs | **Shortlisted, Session 13** | Alpha over the twin 4.16% a year before 2015 (t = 2.09), −0.25% in the design window; 1.70% walk-forward; posterior probability 0.88 after costs (0.95 over cash); proving it at 95% would take 31 years; in Module IV, its return is mostly momentum-factor exposure (orthogonalized Sharpe ratio −0.10), and no allocation that includes it beat holding SPY out of sample (SPA p = 0.40) |
| C. Short-term reversal | Last week's laggard sectors outperform | **Rejected, Session 8** | −1.62% a year before costs; turnover 274% of capital a week |
| D. LLY–NVO pair | The spread is cointegrated and reverts | **Rejected, Session 9** | No test rejects a unit root in any window; the hedge ratio drifted from 1.13 to 0.66 and back to 0.95 |
| E. Short-volatility overlay | Implied volatility exceeds what is later realized | Session 24 | |
| F. Protection overlay | A put spread or collar raises long-run growth by cutting deep drawdowns | Session 30 | |

## Topics added after the course survey

Topics that two or more surveyed courses teach, with where this workshop now covers them:

| Topic | Where |
|---|---|
| VaR and expected shortfall, with VaR backtesting | Session 17 |
| GARCH and HAR volatility forecasting, fed into position sizing | Sessions 18 and 24 |
| Order types, the closing auction and implementation shortfall | Session 11, and measured on paper fills in Session 33 |
| Binomial trees and American exercise (SPY options are American and pay dividends) | Session 21 |
| Fixed income: discounting, term structure, duration | Session 15 |
| Futures: basis, carry, roll; the VIX term structure | Session 26 |
| PCA and statistical factor models | Session 18 |
| Black–Litterman | Session 19 |
| Equal-weight against cap-weight indexes | Session 10 (RSP against today's members) and the dossier's benchmarks |
| Production: scheduling, reconciliation, monitoring | Sessions 32 and 33 |
| Margin and regulation | Session 20 |

No surveyed course covers event studies, taxes and wash sales, or position reconciliation. Session 6 now ends with an event study of Lilly's earnings releases, dated by EDGAR's acceptance time. Reconciliation is part of Session 33. Taxes, including wash sales, get a section in Session 31.

## How professional quants work, and where the workshop teaches it

A search of practitioner talks on YouTube produced 21 confirmed videos. Twelve workflow stages recur across them:

| Stage practitioners describe | Sessions |
|---|---|
| Start from a concrete question or hypothesis | 0, every session's opening |
| Choose and budget the project against its cost and decay | 31 |
| Get and clean the data, point in time | 1, 10 |
| Decide sampling, labels and features | 8, 28 |
| Fit the simplest model first | 3, 27 |
| Backtest while counting every trial | 4, 11, 12, 13 |
| Peer review, with a written prediction of live performance | 14, 31 |
| Turn forecasts into positions and a portfolio | 16, 18, 19, 20 |
| Risk: factor and idiosyncratic attribution, tails | 17, 18, 30 |
| Productionize and execute | 11, 32 |
| Monitor live results and decay | 33 |
| Retire or change a strategy without sunk-cost bias | 33 |

## Data

| Data | Source | Cost | Sessions |
|---|---|---|---|
| Daily prices and dividends | Yahoo Finance through yfinance | Free; unofficial | Most sessions |
| Factor returns, risk-free rate, sorted portfolios | Kenneth R. French Data Library | Free; the daily risk-free rate is rounded to 0.01% a day, so short spans are better served by T-bills | 3, 4, 7, 13 and later |
| Company filings | SEC EDGAR through edgartools | Free; requires an identity | 5, 6, 10 |
| S&P 500 members and join dates | Wikipedia (CC BY-SA 4.0), snapshot in `lab/snapshots/` | Free | 10 |
| Treasury yields | FRED through pandas-datareader | Free | 15 |
| Survivorship-free single stocks | CRSP through WRDS, or Norgate | Paid; optional | Not required: Session 10 uses RSP and the French portfolios instead |
| Historical option chains | Cboe DataShop, ORATS or OptionMetrics | Paid | 24, 25 (or the Cboe benchmark indexes and simulated chains) |
| Paper trading | A broker's paper-trading API | Free account | 32, 33 |

## Sources

### Practitioner talks

How each was checked: **T** full transcript; **P** the papers or slides the talk is built on; **S** a third-party summary of the transcript; **D** title and description only. Claims from S and D sources carry that qualification wherever the sessions use them.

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

### Courses surveyed

| Course | Provider | Syllabus or page |
|---|---|---|
| Machine Learning for Trading (CS 7646) | Georgia Tech | [lucylabs.gatech.edu/ml4t](https://lucylabs.gatech.edu/ml4t) |
| Topics in Mathematics with Applications in Finance (18.S096, now 18.642) | MIT OpenCourseWare | [18.S096 syllabus](https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/pages/syllabus) |
| Financial Engineering and Risk Management | Columbia, on Coursera | [coursera.org/specializations/financialengineering](https://www.coursera.org/specializations/financialengineering) |
| MSc in Financial Engineering | WorldQuant University | [wqu.edu/programs/mscfe](https://wqu.edu/programs/mscfe) |
| Quant Finance Lectures (Quantopian, QuantRocket edition) | QuantRocket | [Introduction](https://www.quantrocket.com/codeload/quant-finance-lectures/quant_finance_lectures/Introduction.ipynb.html) |
| Learning Center | QuantConnect | [Course structure](https://www.quantconnect.com/docs/v2/cloud-platform/learning-center/course-structure) |
| EPAT | QuantInsti | [quantinsti.com/epat](https://www.quantinsti.com/epat) |
| Mean Reversion Strategies (Ernest Chan) | Quantra | [Course page](https://quantra.quantinsti.com/course/python-mean-reversion-strategies-ernest-chan) |
| Certificate in Quantitative Finance | CQF | [Program structure](https://www.cqf.com/program/program-structure) |
| Machine Learning for Trading | Google Cloud and NYIF, on Coursera | [coursera.org/specializations/machine-learning-trading](https://coursera.org/specializations/machine-learning-trading) |
| Investment Management with Python and Machine Learning | EDHEC, on Coursera | [coursera.org/specializations/investment-management-python-machine-learning](https://www.coursera.org/specializations/investment-management-python-machine-learning) |
| AI Trading Strategies | Udacity | [udacity.com/course/ai-trading-strategies--nd881](https://udacity.com/course/ai-trading-strategies--nd881) |
| Valuation | Aswath Damodaran, NYU Stern | [Course page](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/equityUG.html) |
| Financial Markets (ECON 252) | Robert Shiller, Yale | [oyc.yale.edu/node/665](https://oyc.yale.edu/node/665) |
| Algorithmic Trading Using Python | freeCodeCamp | [Course announcement](https://www.freecodecamp.org/news/algorithmic-trading-using-python-course/) |
| Mastering Backtesting | Hudson & Thames | [hudsonthames.org](https://hudsonthames.org/) |
| pysystemtrade and systematic trading material | Robert Carver | [qoppac.blogspot.com/p/pysystemtrade.html](https://qoppac.blogspot.com/p/pysystemtrade.html) |
| MS&E 448 | Stanford | [web.stanford.edu/class/msande448](https://web.stanford.edu/class/msande448/) |

Learning-science sources: Dunlosky and colleagues' review of study techniques, which rates practice testing and spaced practice as the two techniques of high utility ([summary](https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html)), and research on the expertise-reversal effect ([Kalyuga, 2007](https://link.springer.com/article/10.1007%2Fs10648-007-9054-3)).

## Failure modes built in from the start

Several failures common in real research projects are taught where they first arise, rather than discovered later:

| Failure | Where the workshop prevents it |
|---|---|
| A holdout that moves, or that code can read by accident | Session 13 seals everything after 2025 with a guard in the data loader; Session 31 opens it once |
| Splicing two downloads of Yahoo's adjusted close, which Yahoo re-adjusts after every dividend | Session 1 (why the cache freezes a download) and Session 10 |
| Treating a model's mixture weights or classifier scores as probabilities | Sessions 28 and 29 calibrate them first |
| Backtest and live code computing features differently | Session 32 runs one code path for both, tested by replaying a past day |
| Pass marks set after the scores are known | Session 13's decision rule and Session 31's written predictions come first |

## Open decisions

1. Historical option chains for Sessions 24 and 25, or a design that uses the Cboe benchmark indexes and simulated chains. Paid sources include Cboe DataShop and options APIs such as Skylit's, which reports the move options priced before each earnings release. Any paid source stays optional, and its data is not redistributed.
2. The broker for paper trading in Sessions 32 and 33. The pipeline is written against a small interface so that any broker with a paper API fits.
3. Publishing the workshop on the library site. That needs a `book.json`, a curriculum and a renderer for the session markdown, as `tools/spx.py` does for the trading book.
