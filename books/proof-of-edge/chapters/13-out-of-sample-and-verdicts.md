# Session 13: Out-of-sample tests, purged cross-validation and the verdicts

In this session, the two remaining candidates face the test the whole module has built toward. You write the decision rule down. Then you test Candidate B on 2007 to 2014, data the workshop never used to design it, against the passive choice it would replace. You choose its lookback by walk-forward selection, which never sees its own test period. You run combinatorial purged cross-validation to get many out-of-sample results instead of one. You test Candidate A on six decades of data and on the fund an investor could have bought. You charge B for its trading and its financing. Finally, you combine each estimate with a skeptical prior, apply the rule, and seal the data that comes after the workshop's window for one last test.

The question for the account: *which candidates earn a place on the shortlist, by a rule that names its benchmarks and samples in advance?*

## Objectives

- Write a decision rule that names each candidate's benchmark and the sample for each condition.
- Test a strategy on data from before its design window, against the passive choice it would replace.
- Run walk-forward selection with skfolio's `WalkForward` splitter.
- Run combinatorial purged cross-validation with skfolio's `CombinatorialPurgedCV`, and read the spread of out-of-sample results.
- Charge a long–short strategy for trading and for the interest a retail account does not earn on short proceeds.
- Update an estimated information ratio with a normal prior, and a win rate with a beta prior.
- Compute the minimum track record length that would prove an edge.
- Seal a holdout period in code, so that no session can look at it early.
- Decide Candidates A and B.

## Before you begin

- Complete Session 12.
- Allow about 3 hours. It works well in two sittings: the rule and Candidate B first, then Candidate A, the verdicts and the seal.
- You create `edgelab/validation.py` and add a guard to `edgelab/data.py`.
- The notebook is `notebooks/s13_validation.py`. It downloads data back to 2005 for the ETFs, to 2013 for QUAL and to 1963 for the French portfolios.

## Write the rule first

A rule written after the results can always be written to fit them. Write this one in your journal and commit it before you run anything:

> A candidate's edge is the return it adds over the passive choice it would replace. For A, that is the market. For B, it is its **passive twin**: the same five ETFs with the same volatility scaling, always long. The edge is the alpha of a regression on that benchmark, and its information ratio is that alpha divided by the regression's residual volatility. A candidate enters the shortlist only if all three hold:
>
> 1. Its edge is positive on data it was not designed on.
> 2. Its edge is positive with no hindsight in its parameters: walk-forward for B, and for A the fund you could have bought.
> 3. On all the data, after costs, the posterior probability that the edge's true information ratio is above zero is at least 0.8.

The rule also needs the sample for each condition, named before the tests:

| Condition | Candidate A | Candidate B |
|---|---|---|
| 1. Data not used to design it | French portfolios, 1963 to 2012 | 2007 to 2014 |
| 2. No hindsight in parameters | QUAL, from its launch in July 2013 to 2025 | Walk-forward, 2010 to 2025 |
| 3. All the data, after costs | QUAL, July 2013 to 2025, net of its fees | 2007 to 2025, net of trading costs and financing |

Session 12 showed why B's benchmark matters. B is long more often than short, so it collects part of what its ETFs earn just by being held. Against cash, that looks like an edge. Against the passive twin, only the timing counts.

The rule is a judgment, and other thresholds are defensible. Two weaknesses belong in your journal with it.

- **It was written late.** Sessions 8, 11 and 12 had already shown Candidate B's results on 2016 to 2025. A rule written after seeing some results can still be bent toward them. Clinical trials call the cure pre-registration: the rule is fixed before any data is seen. Here, the honest course is to say which choice matters most. For B it is the sample: on the design window alone, B fails condition 3, and on all the data it passes.
- **Conditions 1 and 2 are weak.** They ask only for a positive number, not a significant one. Condition 3 carries the decision.

## Write the validation module

Create `edgelab/validation.py`. Walk-forward selection uses skfolio's `WalkForward` splitter: train on 36 months, choose the best variant, hold it for the next 12, then move forward 12 months and repeat. Only the held months count.

```python
import numpy as np
import pandas as pd
from scipy import stats as st


def walk_forward(variants, train_size, test_size, periods=12):
    from skfolio.model_selection import WalkForward

    data = variants.dropna()
    oos, chosen = [], {}
    for train, test in WalkForward(train_size=train_size, test_size=test_size).split(data.to_numpy()):
        t = data.iloc[train]
        best = (t.mean() / t.std(ddof=1)).idxmax()
        piece = data.iloc[test][best]
        oos.append(piece)
        chosen[piece.index[0]] = best
    return pd.concat(oos).rename("walk-forward"), pd.Series(chosen, name="chosen")
```

Walk-forward gives one out-of-sample path. **Combinatorial purged cross-validation** (CPCV), from López de Prado, gives many. It cuts the data into blocks and uses every combination of test blocks, training on the rest. It also **purges** observations next to each test block from training, and **embargoes** some after it. That stops information from the test period leaking into training through overlapping returns or slowly changing signals. Add it to `edgelab/validation.py`, with a function that shows each block on its own:

```python
def cpcv_sharpes(variants, n_folds=6, n_test_folds=2, purge=1, embargo=1, periods=12):
    from skfolio.model_selection import CombinatorialPurgedCV

    data = variants.dropna()
    out = []
    cv = CombinatorialPurgedCV(n_folds=n_folds, n_test_folds=n_test_folds,
                               purged_size=purge, embargo_size=embargo)
    for train, tests in cv.split(data.to_numpy()):
        t = data.iloc[train]
        best = (t.mean() / t.std(ddof=1)).idxmax()
        test = data.iloc[np.concatenate(tests)][best]
        out.append(test.mean() / test.std(ddof=1) * np.sqrt(periods))
    return pd.Series(out, name="out-of-sample Sharpe")


def fold_sharpes(returns, n_folds=6, periods=12):
    r = returns.dropna()
    rows = []
    for block in np.array_split(np.arange(len(r)), n_folds):
        piece = r.iloc[block]
        rows.append({"from": piece.index[0].date(), "to": piece.index[-1].date(),
                     "Sharpe": piece.mean() / piece.std(ddof=1) * np.sqrt(periods)})
    return pd.DataFrame(rows)
```

With 6 folds and 2 test folds, there are 15 splits. Each produces an out-of-sample Sharpe ratio for whichever variant won its training set.

Next, add the Bayesian updates. A **prior** says what you believed before the data. For a strategy's true Sharpe ratio or information ratio, a skeptical prior is a normal distribution centered on zero with a standard deviation of 0.5: most strategies have no edge, and few have a ratio above 1. Combined with a normal likelihood, the **posterior** is normal. Its mean pulls the estimate toward the prior, more strongly when the estimate is noisy. Add both updates to `edgelab/validation.py`, with a helper that reads the information ratio from a fitted regression:

```python
def sharpe_posterior(sharpe, se, prior_mean=0.0, prior_sd=0.5):
    w = prior_sd ** 2 / (prior_sd ** 2 + se ** 2)
    mean = prior_mean + w * (sharpe - prior_mean)
    sd = float(np.sqrt(w) * se)
    return {"posterior mean": float(mean), "posterior sd": sd, "weight on data": float(w),
            "P(true Sharpe > 0)": float(1 - st.norm.cdf(0, mean, sd))}


def win_rate_posterior(wins, losses, a=1.0, b=1.0):
    post = st.beta(a + wins, b + losses)
    low, high = post.ppf([0.025, 0.975])
    return {"posterior mean": float(post.mean()), "ci_low": float(low), "ci_high": float(high)}


def information_ratio(results, periods=12):
    return float(results.params["const"] * periods / np.sqrt(results.mse_resid * periods))
```

The weight on the data is prior variance over prior variance plus squared standard error. A ratio estimated from 10 years has a standard error of about 1/√10 = 0.32, so with a prior standard deviation of 0.5 the data gets a weight of 0.71. `win_rate_posterior` is the same idea for a win rate, with a beta prior. You use it in Session 33 for live trades.

To test the module, run:

```bash
pytest tests/test_validation.py
```

The tests build four variants, one of which always has a higher mean. Walk-forward must choose it in every window, and every CPCV split must give it a positive Sharpe ratio. The posterior tests check the weight formula and the beta-binomial mean against closed forms. The other tests belong to later sections of this session.

## Candidate B before 2015

The workshop chose Candidate B's rule in Session 8 using 2015 to 2025. Data from before 2015 played no part. The notebook joins 2005 to 2014 to the original window with `pit.splice_adjusted` from Session 10, so that two downloads cannot invent a return where they meet. Because the commodity ETF, DBC, started in 2006, and the rule needs a year of history, the combined sample starts in March 2007.

The notebook measures B's edge as the rule defines it. `edge` regresses B's monthly excess returns on the passive twin's, with `zero_cost=True` because both are already in excess of cash.

Run Step 2. The output is similar to the following:

```
Months: 2007-03-31 to 2025-12-31
                              2007-2014 (before)  2016-2025 (design window)
Sharpe against cash                       1.0168                     0.1560
Sharpe of the passive twin              0.4255                     0.7153
alpha over passive (annual)               0.0416                    -0.0025
t-statistic                               2.0933                    -0.1644
months                                   94.0000                   119.0000
Trend sleeve, September 2008 to February 2009: 0.0718
```

Before 2015, the 12-month rule had a Sharpe ratio of 1.02 over 94 months, against 0.43 for its passive twin. Its alpha over the twin was 4.16% a year, with a t-statistic of 2.09. Much of that came in the 2008 crisis: from September 2008 to February 2009, the sleeve gained 7.18% while stocks fell.

The design window tells a different story. There, holding the twin earned a Sharpe ratio of 0.72 and the trend rule 0.16, and B's alpha over the twin was −0.25% a year. In the decade the workshop designed it on, the timing added nothing.

One qualification belongs in the journal. The 12-month lookback comes from Moskowitz, Ooi and Pedersen's 2012 paper, whose data included 2008. So 2007 to 2014 is out of sample for this workshop's choices, but not for the idea's origin. This is common, and the honest response is to say so, not to discard the test.

## Choose the lookback without hindsight

To run walk-forward selection over the six lookbacks from 2007 to 2025, run Step 3. The output is similar to the following:

```
Out-of-sample months: 180  Sharpe: 0.2958
chosen
6m     4
3m     4
2m     4
12m    2
9m     1
Name: count, dtype: int64
Always 12 months, same months: 0.3908
Walk-forward alpha over passive: 0.0170  t-statistic: 1.3415
```

Choosing the lookback every year from the past three years gave an out-of-sample Sharpe ratio of 0.30 over 180 months. The choice kept changing, as Session 12's PBO predicted. Holding the 12-month rule throughout did better, at 0.39. Selection added nothing, which supports keeping the lookback fixed. Against the passive twin, the walk-forward returns had an alpha of 1.70% a year, with a t-statistic of 1.34: positive, as condition 2 asks, and not significant.

To get the spread of out-of-sample results, run Step 4. B's signal looks back 12 months, so a training month just after a test block computes its signal from test-block returns. The notebook therefore sets the embargo to 12 months. The output is similar to the following:

```
count   15.0000
mean     0.3374
min     -0.0669
50%      0.3617
max      0.8406
Name: out-of-sample Sharpe, dtype: float64
Share of splits with a positive out-of-sample Sharpe: 0.933
         from          to  12m Sharpe
0  2007-03-31  2010-04-30      1.0296
1  2010-05-31  2013-06-30      0.6644
2  2013-07-31  2016-08-31      0.6397
3  2016-09-30  2019-10-31     -0.0246
4  2019-11-30  2022-11-30      0.2418
5  2022-12-31  2025-12-31      0.5753
```

Across 15 purged splits, the out-of-sample Sharpe ratio against cash averaged 0.34 and was positive in 14 of 15. Read that count with care. The 15 splits reuse six blocks: each block appears in five test sets. The table shows the 12-month rule in each block. It was positive in five of the six, and the block from September 2016 to October 2019 was flat. So 14 of 15 is closer to "positive in most periods" than to 14 independent confirmations.

Purging and the embargo change little here. Monthly returns do not overlap, so the only leak runs through the 12-month signal. Compared with no purging and no embargo, the settings here change four of the 15 splits. For labels that overlap, such as 20-day returns sampled every day, purging matters much more.

## Candidate A over six decades

Candidate A's idea, that profitable companies earn more, was published by Novy-Marx in 2013. The French library's profitability portfolios start in July 1963. That allows a look before publication and after it. The high-minus-low spread costs nothing to hold, so its regression uses `zero_cost=True`, as in Session 7. Run Step 5. The output is similar to the following:

```
1963-2012 (before Novy-Marx 2013)
                estimate  t_stat  ci_low  ci_high
top quintile      0.0138  2.1006  0.0009   0.0267
high minus low    0.0399  2.4180  0.0076   0.0723

2013-2025 (after)
                estimate  t_stat  ci_low  ci_high
top quintile      0.0137  1.2665 -0.0075   0.0349
high minus low    0.0629  2.2073  0.0070   0.1187
```

The rows are CAPM alphas. Over 50 years before publication, the most profitable quintile beat the market by 1.38% a year, with a t-statistic of 2.10, and the spread between the top and bottom quintiles earned 3.99% a year. After publication, the quintile beat the market by about the same, 1.37%, with too few years to be significant, and the spread earned 6.29%.

Two cautions keep this from being a clean test:

- **1963 to 2012 is where the idea came from.** Novy-Marx's own sample ran from 1963 to 2010. So the years before publication are in-sample for the idea, not out of sample. And 2013 to 2025 overlaps the window Session 7 used to design Candidate A. No sample here is out of sample for both.
- **The sort is not Novy-Marx's.** He sorted on gross profitability: revenue minus the cost of goods sold, over assets. The French library sorts on operating profitability, which Fama and French defined in 2015.

The paper premium looks real and stable. But Session 11 showed that the fund an investor could buy, QUAL, delivered none of it from 2015 to 2025.

## Charge B for trading and financing

Candidate B's returns so far are gross. They also assume that each short position earns the risk-free rate on its sale proceeds, as an institution's would. A retail account usually earns nothing on short proceeds, and may pay a fee to borrow the shares. Run Step 6, which charges 5 basis points per dollar traded and pays no interest on short proceeds. The output is similar to the following:

```
                                        2007-2025  2016-2025
trading at 5 bps (annual)                  0.0009     0.0011
no interest on short proceeds (annual)     0.0027     0.0048
edge before costs (annual)                 0.0245     0.0078
```

Trading costs little: 0.09% to 0.11% a year. The lost interest costs more, because rates were higher in the later years: 0.48% a year over the design window, against a gross excess return of 0.78%. For a long–short sleeve, financing can matter more than commissions. This step charges no borrowing fee, which is usually small for ETFs this liquid. Exercise 5 adds one.

## Update with a prior, and decide

To combine each estimate with the skeptical prior, run Step 7. Each estimate is an information ratio: alpha over the candidate's benchmark, divided by residual volatility. For Candidate A, the benchmark is the market and the fund is QUAL over its whole life. The output is similar to the following:

```
QUAL from 2013-07-19  CAPM alpha: 0.0014  t-statistic: 0.1429
                                         posterior mean  posterior sd  weight on data  P(true Sharpe > 0)
B over passive, 2007-2025, after costs           0.2456        0.2093          0.8248              0.8797
B over passive, 2007-2025, before costs          0.3083        0.2093          0.8248              0.9297
B over cash, 2007-2025, after costs              0.3461        0.2093          0.8248              0.9509
B over cash, 2016-2025, before costs             0.1112        0.2681          0.7126              0.6608
A as QUAL, July 2013-2025                        0.0287        0.2467          0.7566              0.5464
A as the paper portfolio, 1963-2025              0.3089        0.1226          0.9398              0.9941
```

The last column is the posterior probability that the true ratio is above zero. Apply the rule, one candidate at a time.

**Candidate B, the trend sleeve, passes.**

1. Before its design window, its alpha over the passive twin was 4.16% a year, with a t-statistic of 2.09.
2. Walk-forward selection earned an alpha over the twin of 1.70% a year, positive as the condition requires.
3. On all the data, after costs and with no interest on short proceeds, the posterior probability of a positive information ratio over the twin is 0.88, above 0.8. Against cash it is 0.95.

On the design window alone, B would have failed: its posterior against cash was 0.66, and its alpha over the twin was negative. B passes because of 2007 to 2014, and much of that is 2008. That is how trend following has tended to earn its keep: in a few long crises. Holding B is a bet that such crises recur, and the journal should say so. Candidate B enters the shortlist with its 12-month lookback fixed, because Session 12 and Step 3 both showed that tuning the lookback adds nothing.

**Candidate A, the quality tilt, fails.**

1. Before publication, its top quintile beat the market by 1.38% a year, with a t-statistic of 2.10. That is the sample the idea came from, so condition 1 is met only on paper.
2. The fund you could have bought, QUAL, earned a CAPM alpha of 0.14% a year over its whole life, with a t-statistic of 0.14: positive, and indistinguishable from zero. Over the workshop's window alone it was −0.09% a year, as Session 11 showed.
3. The posterior probability of a positive information ratio for that fund is 0.55, well below 0.8.

Condition 3 decides. The paper portfolio's own posterior is 0.99: the premium may well be real. It did not reach an investor at a cost this workshop can pay. Candidate A is rejected as an edge. Session 19 can still consider profitability as a factor exposure, judged by what it does to the portfolio's risk.

Record both decisions in your journal, with the numbers that decided them. The shortlist entering Module IV holds one candidate, B, beside the original SPY position. Holding only SPY would also have been a valid outcome.

## How long a record proves an edge

A posterior of 0.88 depends on the prior. A frequentist asks a different question: how many years of returns would it take to reject "no edge" at 95% confidence? Bailey and López de Prado (2012) call the answer the **minimum track record length**. It is the number of periods n at which the probabilistic Sharpe ratio from Session 12 reaches 95%:

n = 1 + [1 − γ₃·SR + (γ₄ − 1)/4 · SR²] × (z₀.₉₅ / SR)²

SR is the per-period Sharpe ratio, γ₃ the skew, γ₄ Pearson's kurtosis and z₀.₉₅ = 1.645. Add it to `edgelab/validation.py`:

```python
def min_track_record(sharpe, skew, kurtosis, benchmark=0.0, confidence=0.95):
    if sharpe <= benchmark:
        return float("inf")
    z = st.norm.ppf(confidence)
    return float(1 + (1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe ** 2) * (z / (sharpe - benchmark)) ** 2)
```

`test_min_track_record_is_where_psr_reaches_the_confidence` checks the known answer for normal returns, and that the PSR at that length is exactly 0.95. Run Step 8. It measures B after costs: over cash, and over the passive twin by subtracting the twin's return times B's regression beta. The output is similar to the following:

```
                         monthly Sharpe  months observed  years needed at 95%
over passive, 2007-2025          0.0861         226.0000              31.0137
over cash, 2007-2025             0.1211         226.0000              15.7247
over cash, 2016-2025             0.0110         119.0000           1,852.2783
```

Over cash, B's 18.8-year record is longer than the 15.7 years its Sharpe ratio needs. Over the passive twin, the edge that matters, it would need 31 years. On the design window alone, the answer is absurd: 1,852 years. A small edge takes decades to prove. Session 33 uses the same function to judge four weeks of paper trading. No four-week record can prove an edge this size. It can only catch one that is broken.

## Seal the future

Every number so far comes from data that ends on December 31, 2025. The days since then have been seen by nobody in this workshop. That makes them the most valuable test left: one that no choice could have been fitted to. Session 31 runs the shortlist on them once.

A holdout stays sealed only if it is a fixed date, enforced in code. A promise not to look fails the first time a notebook asks for "data up to today". So add a guard to `edgelab/data.py`, and start `load_prices` with a call to it. The new `load_prices` replaces the one from Session 1:

```python
SEALED_FROM = "2026-01-01"


class SealedDataError(RuntimeError):
    pass


def require_unsealed(end):
    if pd.Timestamp(end) >= pd.Timestamp(SEALED_FROM) and os.environ.get("EDGELAB_UNSEAL") != "1":
        raise SealedDataError(f"Data from {SEALED_FROM} on is sealed until Session 31. "
                              "Set EDGELAB_UNSEAL=1 only for that test.")


def load_prices(ticker, start=START, end=END, refresh=False):
    require_unsealed(end)
    path = cache_dir() / f"{ticker}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import yfinance as yf

    # yfinance treats `end` as exclusive, so ask for one more day.
    stop = (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    raw = yf.Ticker(ticker).history(start=start, end=stop,
                                    auto_adjust=False, actions=True)
    prices = raw.rename(columns={
        "Open": "open", "High": "high", "Low": "low", "Close": "close",
        "Adj Close": "adj_close", "Dividends": "dividends", "Volume": "volume",
    })[PRICE_COLUMNS]
    prices.index = pd.DatetimeIndex(raw.index.tz_localize(None).normalize(), name="date")
    prices.to_csv(path)
    return prices
```

The date is fixed, not "the last 15% of the data". A share would move as data is added, and quietly unseal days that were meant to stay hidden. `test_sealed_prices_refuse_to_load` asks for prices up to March 2026, and requires a refusal before any download. Run Step 9. The output is the following:

```
Refused: Data from 2026-01-01 on is sealed until Session 31. Set EDGELAB_UNSEAL=1 only for that test.
```

The seal guards prices, and every backtest in this workshop starts from prices. Session 6 read Lilly's fiscal 2025 10-K, labeled as hindsight, and no candidate uses it. Exercise 6 extends the guard to the other loaders.

## Exercises

1. Change the rule's threshold in condition 3 from 0.8 to 0.95. Would Candidate B still pass? Write the answer before you check.
2. Rerun Step 4 with 8 folds and 3 test folds. How many splits are there, and does the share of positive results change?
3. Use `win_rate_posterior` on Candidate B's monthly returns from 2007 to 2025: count the positive and negative months. What is the posterior win rate, and its interval?
4. Repeat Step 5 for the investment sort. Does the low-investment quintile show the same pattern before and after its factor was published in 2015?
5. Add a borrowing fee of 0.5% a year on B's short positions to Step 6. Does B still pass condition 3?
6. Add `require_unsealed` to `load_factors` and `load_many` in your copy, and a test for each. Which other function could leak sealed data?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 13: out-of-sample tests, purged CV, posteriors and verdicts"
```

## Check your understanding

1. Why must the decision rule be written before the tests run?

    <details><summary>Answer</summary>

    Afterward, a rule can always be chosen to admit or reject whatever the results favor. That turns the test into a description of the results. Writing the rule first makes the test capable of failing.

    </details>

1. Walk-forward selection gave a Sharpe ratio of 0.30 and the fixed 12-month rule gave 0.39 on the same months. What does that say about tuning the lookback?

    <details><summary>Answer</summary>

    Choosing the lookback from recent performance did worse than not choosing at all. The in-sample ranking of lookbacks did not persist, which is what Session 12's PBO of 0.75 predicted.

    </details>

1. On 2016 to 2025, Candidate B had a Sharpe ratio of 0.16 against cash, and its passive twin 0.72. Why is the twin, not cash, the benchmark for B's edge?

    <details><summary>Answer</summary>

    B is long more often than short, so part of its return comes from simply holding its ETFs, which needs no signal. The basket holds the same ETFs with the same scaling, so the alpha over it is what the timing itself adds. On that design window, the timing added nothing.

    </details>

## Summary

- The decision rule names each candidate's benchmark and the sample for each condition. B's benchmark is its passive twin, not cash. The rule was written after some results were known, and condition 3 carries the decision.
- Before its design window, B's alpha over the passive twin was 4.16% a year, with a t-statistic of 2.09. On the design window it was −0.25%.
- Walk-forward selection earned an alpha over the twin of 1.70% a year. The 12-month rule was positive in 5 of the 6 CPCV blocks, and 14 of 15 splits.
- Lost interest on short proceeds cost B 0.48% a year over 2016 to 2025, more than trading did. After costs, B's posterior probability of a positive edge over the twin is 0.88. It passes.
- Proving B's edge over the twin at 95% confidence would take about 31 years of returns.
- Candidate A's paper premium was 1.38% a year over 50 years, but QUAL, the fund an investor could buy, had a posterior probability of 0.55. It fails.
- Data from January 1, 2026, on is sealed in code until Session 31.
- The shortlist for Module IV is SPY plus Candidate B.

## Next session

In Session 14, you audit someone else's strategy. A fictional repository claims a Sharpe ratio above 6. You reproduce its number, run the audit checklist and three tests that need no trust, and find what is left.
