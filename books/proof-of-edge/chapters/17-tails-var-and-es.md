# Session 17: Sharpe, tails, drawdowns, value at risk and expected shortfall

In this session, you measure the bad days. A Sharpe ratio summarizes a whole distribution with two numbers, and the account is hurt by its left tail. You compute value at risk and expected shortfall for SPY four ways, and backtest two forecasts of them day by day, with the tests regulators use. You check whether risk grows with the square root of time, as every annualized number assumes. Then you look at Candidate B's tails, and at how deep the account's drawdown could have been.

The question for the account: *how much can the account lose on a bad day, a bad month and a bad decade, and how far can you trust each answer?*

## Objectives

- Compute historical and normal value at risk (VaR) and expected shortfall (ES), and check them against empyrical-reloaded.
- Test whether volatility scales with the square root of time, and correct an annual Sharpe ratio for autocorrelation with Lo's formula.
- Forecast VaR one day ahead without look-ahead, by historical simulation and by filtered historical simulation with a GJR-GARCH model from arch.
- Backtest a VaR forecast with Kupiec's test of the breach rate and Christoffersen's test of clustering.
- Estimate the distribution of the account's maximum drawdown by bootstrap.

## Before you begin

- Complete Session 16.
- Allow about 2.5 hours.
- You create `edgelab/risk.py`, and add two functions to `edgelab/stats.py`.
- The notebook is `notebooks/s17_tails.py`.

## Two measures of a bad day

**Value at risk** at level α is the loss that is exceeded with probability 1 − α. A one-day 99% VaR of 3% says that on 1 day in 100, the account should lose more than 3%. It says nothing about how much more.

**Expected shortfall** answers that. It is the average loss on the days beyond the VaR:

ES_α = −E[r | r ≤ −VaR_α]

ES is always at least as large as the VaR at the same level. It is also coherent in the sense of Artzner, Delbaen, Eber and Heath (1999): the ES of two positions combined is never more than the sum of their ES. VaR can break that rule, so a diversified book can show a larger VaR than its parts. For both reasons, the Basel Committee's market-risk rules replaced the 99% VaR with a 97.5% ES as the measure for bank capital.

Each measure can be estimated in two simple ways. **Historical** estimates read the quantile and the tail average straight from past returns. **Normal** estimates assume the returns are normal, with the sample mean μ and standard deviation σ:

VaR_α = −(μ + z_(1−α)·σ), ES_α = −(μ − σ·φ(z_(1−α)) / (1 − α))

where z_(1−α) is the normal quantile, −2.326 at 99%, and φ is the normal density. At 99%, the normal ES is 2.665σ.

## Write the tail measures

Create `edgelab/risk.py` and start it with the four estimates. Session 20 uses the first two, so both report a loss as a positive fraction of the account:

```python
import numpy as np
import pandas as pd
from scipy import stats as st

from .returns import max_drawdown
from .simulate import bootstrap_returns, wealth_paths


def historical_var(returns, level=0.99):
    return float(-np.quantile(returns.dropna(), 1 - level))


def historical_es(returns, level=0.99):
    r = returns.dropna()
    return float(-r[r <= np.quantile(r, 1 - level)].mean())


def normal_var(returns, level=0.99):
    r = returns.dropna()
    return float(-(r.mean() + st.norm.ppf(1 - level) * r.std(ddof=1)))


def normal_es(returns, level=0.99):
    r = returns.dropna()
    tail = 1 - level
    return float(-(r.mean() - r.std(ddof=1) * st.norm.pdf(st.norm.ppf(tail)) / tail))
```

Read `test_var_and_es_of_normal_returns`. It draws 400,000 normal days with a daily volatility of 1%. All four functions must then return 2.326% for the VaR and 2.665% for the ES, within 2%. On normal data, the historical and normal estimates agree. On real data, they do not.

Before you run Step 1, write in your journal your guess for SPY's one-day 99% VaR over 2015 to 2025. SPY's daily volatility was about 1.1%.

Run Step 1. The output is similar to the following:

```
One-day loss, as a fraction of the account, 2015 to 2025
                95.0%  97.5%  99.0%
historical VaR 0.0167 0.0232 0.0322
historical ES  0.0272 0.0349 0.0468
normal VaR     0.0179 0.0214 0.0255
normal ES      0.0226 0.0256 0.0293

empyrical-reloaded at 99%: VaR 0.0322 ES 0.0468
Worst day: 2020-03-16 -0.1094
```

empyrical-reloaded gives the same 99% VaR and ES to four decimal places, so the functions pass their library check. Three things stand out:

- **At 95%, the normal model is close.** It puts the VaR at 1.79% against 1.67% from history.
- **At 99%, it is far off.** The historical VaR is 3.22%, and the normal one 2.55%. The normal ES, 2.93%, is below even the historical VaR. Fat tails live beyond the 95% line, which is where a risk measure matters most.
- **ES at 97.5% is larger than VaR at 99%.** For normal returns the two are nearly the same, 2.56% against 2.55%. For SPY, the 97.5% ES is 3.49% against a 99% VaR of 3.22%. The Basel switch to ES was not a cosmetic change.

On the worst day, March 16, 2020, SPY fell 10.94%: more than three times the 99% VaR. One day in a hundred is a statement about frequency. It is not a floor under the loss.

## Does risk grow with the square root of time?

Every annualized volatility in this workshop multiplies a daily figure by √252. That is right only if returns are independent. If today's return tends to continue tomorrow, risk grows faster than √T. If it tends to reverse, risk grows more slowly.

The **variance ratio** at horizon h compares the variance of h-day returns with h times the variance of one-day returns. It is 1 when returns are independent. Session 8 used the same statistic on prices. Here it answers a risk question: does a monthly loss look like √21 daily losses?

The same issue affects the Sharpe ratio. Andrew Lo (2002) showed that the usual annual Sharpe ratio, the monthly ratio times √12, is biased when monthly returns are autocorrelated. His correction replaces √q, with q = 12, by

η(q) = q / √(q + 2 Σ_(k=1..q−1) (q − k)·ρ_k)

where ρ_k is the autocorrelation at lag k. Positive autocorrelation makes the usual figure too high. Negative autocorrelation makes it too low.

Add both to `edgelab/stats.py`:

```python
def lo_sharpe(returns, rf=0.0, periods=12, lags=None):
    from statsmodels.tsa.stattools import acf

    ex = _excess(returns, rf)
    q = periods
    k_max = q - 1 if lags is None else min(lags, q - 1)
    rho = acf(ex.to_numpy(), nlags=k_max, fft=False)[1:]
    eta = q / np.sqrt(q + 2 * sum((q - k) * rho[k - 1] for k in range(1, k_max + 1)))
    per_period = ex.mean() / ex.std(ddof=1)
    return {"usual": float(per_period * np.sqrt(q)), "Lo-adjusted": float(per_period * eta),
            "scale used": float(np.sqrt(q)), "scale corrected": float(eta)}


def vol_scaling(returns, horizons=(1, 5, 21, 63), periods=252):
    from arch.unitroot import VarianceRatio

    logr = np.log1p(returns.dropna())
    base = logr.std(ddof=1) * np.sqrt(periods)
    rows = {}
    for h in horizons:
        blocks = logr.groupby(np.arange(len(logr)) // h).sum()
        blocks = blocks.iloc[:-1] if len(logr) % h else blocks
        vol = blocks.std(ddof=1) * np.sqrt(periods / h)
        p = np.nan if h == 1 else float(VarianceRatio(logr.cumsum().to_numpy(), lags=h).pvalue)
        rows[h] = {"annualized vol": vol, "variance ratio": (vol / base) ** 2, "p-value": p}
    return pd.DataFrame(rows).T.rename_axis("horizon")
```

`vol_scaling` sums log returns over non-overlapping blocks of h days, then annualizes each horizon's volatility. If √T holds, every row shows the same number. Its p-value comes from arch's variance-ratio test, which allows for volatility that changes over time.

Read `test_vol_scales_with_root_t_only_without_autocorrelation`. It simulates 20,000 days twice. With independent returns, the 20-day variance ratio is within 0.1 of 1, and the test does not reject. With an autocorrelation of 0.3, the ratio approaches its theoretical value of (1 + ρ)/(1 − ρ) = 1.86, and the test rejects with a p-value below 0.001.

Run Step 2. The output is similar to the following:

```
         annualized vol  variance ratio  p-value
horizon                                         
1                0.1783          1.0000      NaN
5                0.1626          0.8312   0.2016
21               0.1442          0.6539   0.3960
63               0.1553          0.7584   0.2534

SPY's monthly excess returns, first three autocorrelations: -0.145 -0.137 0.022
              usual  Lo-adjusted  scale used  scale corrected
all 11 lags  0.7867       1.0384      3.4641           4.5724
first 2 lags 0.7867       1.1045      3.4641           4.8636
```

Measured from monthly returns, SPY's annual volatility was 14.42%, against 17.83% from daily returns. The variance ratio is 0.65: monthly risk was about two thirds of what √21 daily risk implies. Monthly returns had autocorrelations of −0.145 and −0.137 at the first two lags, so Lo's correction raises the annual Sharpe ratio from 0.79 to between 1.04 and 1.10.

Do not adopt either number. None of the variance-ratio p-values is below 0.2, so the evidence for reversal is weak. Session 2 found the same pattern, and traced most of it to the spring of 2020, when a crash and its recovery followed each other within weeks. A single episode can make a decade look mean-reverting. Report both Sharpe ratios, and say why they differ.

## Forecast VaR without looking ahead

A VaR computed from the whole sample, as in Step 1, describes the past. A risk manager needs a forecast: tomorrow's VaR, from data up to today. Two forecasts are common.

- **Historical simulation** takes the 1% quantile of the last 500 days. It is simple, and it adapts slowly: a calm year sits in the window long after markets have turned.
- **Filtered historical simulation**, from Giovanni Barone-Adesi, Kostas Giannopoulos and Les Vosper (1999), fits a volatility model first. It divides each past return by that day's model volatility, giving standardized shocks with fat tails but no volatility clustering. Tomorrow's VaR is tomorrow's forecast volatility times the 1% quantile of those shocks. The tail shape comes from history, and the scale from today.

The volatility model is GJR-GARCH(1,1), fitted by arch. Session 18 explains it in full. Here it supplies one number a day: tomorrow's volatility.

Add the forecasts and a breach counter to `edgelab/risk.py`:

```python
def rolling_var(returns, level=0.99, window=500, method="historical"):
    f = {"historical": historical_var, "normal": normal_var}[method]
    past = returns.rolling(window).apply(lambda x: f(pd.Series(x), level), raw=True)
    return past.shift(1).dropna().rename(f"{method} VaR")


def filtered_var(returns, level=0.99, min_obs=500, refit_every=21):
    from arch import arch_model

    pct = returns.dropna() * 100
    am = arch_model(pct, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="normal")
    out = []
    for start in range(min_obs, len(pct), refit_every):
        res = am.fit(last_obs=pct.index[start], disp="off")
        z = res.std_resid.dropna()
        q = np.quantile(z, 1 - level)
        stop = min(start + refit_every, len(pct))
        fc = res.forecast(horizon=1, start=pct.index[start - 1], reindex=False)
        sigma = np.sqrt(fc.variance["h.1"].iloc[: stop - start].to_numpy())
        var = -(res.params["mu"] + sigma * q) / 100
        out.append(pd.Series(var, index=pct.index[start:stop]))
    return pd.concat(out).rename("filtered VaR")


def breaches(returns, var):
    both = pd.concat({"r": returns, "var": var}, axis=1).dropna()
    return (both["r"] < -both["var"]).rename("breach")
```

Two lines in `rolling_var` and `filtered_var` keep the forecasts honest. In `rolling_var`, `shift(1)` moves each window's VaR to the next day. In `filtered_var`, `last_obs` is exclusive in arch: a fit with `last_obs` at day t uses returns up to day t − 1. The forecast made on day t − 1 is the one compared with day t. The model is refitted every 21 trading days, about once a month, on all the data so far. Between refits, its parameters stay fixed, but its volatility updates every day.

Read `test_filtered_var_does_not_look_ahead`. It runs the forecast on 800 simulated days, then multiplies every return from day 650 onward by 5 and runs it again. The forecasts up to day 650 must not change, and the later ones must. A test like this is the only reliable way to know a rolling forecast does not peek.

## Backtest the forecasts

A 99% VaR should be breached on 1% of days. Over n days with x breaches, Paul Kupiec's (1995) proportion-of-failures test compares the expected rate p = 0.01 with the observed rate x/n by a likelihood ratio:

LR = −2·[(n − x)·ln(1 − p) + x·ln p] + 2·[(n − x)·ln(1 − x/n) + x·ln(x/n)]

Under the null that the rate is right, LR is chi-squared with one degree of freedom. Kupiec's test only counts. A forecast can have the right number of breaches, all bunched in one bad month. Peter Christoffersen's (1998) independence test checks for that. It compares the chance of a breach on the day after a breach with the chance after a quiet day.

Add both tests to `edgelab/risk.py`:

```python
def kupiec_test(hits, level=0.99):
    n, x, p = len(hits), int(hits.sum()), 1 - level
    observed = x / n

    def loglik(rate):
        if rate in (0.0, 1.0):
            return 0.0 if x in (0, n) else -np.inf
        return (n - x) * np.log(1 - rate) + x * np.log(rate)

    lr = -2 * (loglik(p) - loglik(observed))
    return {"days": n, "breaches": x, "expected": n * p, "rate": observed,
            "LR": lr, "p-value": float(st.chi2.sf(lr, 1))}


def christoffersen_test(hits):
    h = hits.astype(int).to_numpy()
    prev, curr = h[:-1], h[1:]
    n00, n01 = np.sum((prev == 0) & (curr == 0)), np.sum((prev == 0) & (curr == 1))
    n10, n11 = np.sum((prev == 1) & (curr == 0)), np.sum((prev == 1) & (curr == 1))
    p01, p11 = n01 / max(n00 + n01, 1), n11 / max(n10 + n11, 1)
    p = (n01 + n11) / (n00 + n01 + n10 + n11)

    def ll(counts_probs):
        return sum(c * np.log(q) for c, q in counts_probs if c > 0)

    lr = -2 * (ll([(n00 + n10, 1 - p), (n01 + n11, p)])
               - ll([(n00, 1 - p01), (n01, p01), (n10, 1 - p11), (n11, p11)]))
    return {"breach after a breach": p11, "breach after a quiet day": p01,
            "LR": float(lr), "p-value": float(st.chi2.sf(lr, 1))}
```

`test_kupiec_on_a_hand_computed_case` checks the formula on 5 breaches in 250 days. Worked by hand, LR is 1.9568 and the p-value 0.1618. Five breaches in a year is also where the Basel Committee's 1996 backtesting rules move a bank from the green zone to the yellow. Ten or more is red. `test_breaches_on_normal_data_match_the_expected_rate` runs the historical forecast on 6,000 simulated normal days. The breach rate must fall between 0.7% and 1.3%, and Kupiec's test must not reject.

Before you run Step 3, write in your journal how many breaches you expect from each forecast over the 2,265 days from December 2016 to 2025, and in which years.

Run Step 3. The output is similar to the following:

```
Forecasts from 2016-12-28 to 2025-12-31
                           days  breaches  expected   rate     LR  p-value
historical, 500 days 2,265.0000   38.0000   22.6500 0.0168 8.7297   0.0031
filtered, GJR-GARCH  2,265.0000   30.0000   22.6500 0.0132 2.1864   0.1392
                      clustering breach after a breach  clustering breach after a quiet day  clustering p-value
historical, 500 days                            0.1316                               0.0148              0.0003
filtered, GJR-GARCH                             0.0333                               0.0130              0.4148

Breaches by year
date                  2016  2017  2018  2019  2020  2021  2022  2023  2024  2025
historical, 500 days     0     0    10     1    11     0     8     0     2     6
filtered, GJR-GARCH      0     3     6     3     3     4     3     1     4     3
```

The historical forecast fails both tests.

- **Too many breaches.** It was breached 38 times against 22.65 expected. Kupiec's test rejects it, with a p-value of 0.0031.
- **Bunched breaches.** After a breach, the next day was breached 13.16% of the time, against 1.48% after a quiet day. Christoffersen's test rejects independence, with a p-value of 0.0003.
- **The wrong years.** It took 10 breaches in 2018 and 11 in 2020, both in the Basel red zone, and none in 2017, 2021 or 2023. A 500-day window remembers calm for two years, then learns about a storm only after it has hit.

The filtered forecast was breached 30 times. That is still more than 22.65, but Kupiec's test does not reject it, with a p-value of 0.14. Its breaches do not cluster, and they spread across the years, from 1 to 6 a year. Scaling the shocks by current volatility is what fixed it.

## Candidate B's tails

Candidate B trades once a month, so its tails are monthly. Run Step 4. The output is similar to the following:

```
Months: 2016-02-29 to 2025-12-31 (119)
skew                    -0.1644
kurtosis (normal = 3)    3.5598
95% VaR, one month       0.0233
95% ES, one month        0.0319
normal 95% VaR           0.0230
worst month             -0.0406
dtype: float64
              usual  Lo-adjusted  scale used  scale corrected
all 11 lags  0.1560       0.1672      3.4641           3.7131
first 2 lags 0.1560       0.1512      3.4641           3.3568
```

B's monthly returns are close to normal. The skew is −0.16, and the kurtosis is 3.56 against 3 for the normal distribution. Its 95% monthly VaR is 2.33% from history and 2.30% from the normal formula. Its worst month lost 4.06%.

Do not read a 99% tail from these data. A 1% quantile of 119 months rests on one month. At the 95% level, the estimate rests on six. Monthly strategies need longer histories, or simulation, to say anything about their extremes.

B's autocorrelations are small, so Lo's correction moves its Sharpe ratio only from 0.156 to between 0.151 and 0.167. Autocorrelation is not why B's edge is uncertain. Its short history is.

## How deep could the drawdown have been?

A maximum drawdown is the largest fall from a peak. The account had one decade, so it has one drawdown: −33.72%, in 2020. That number is a single draw from a distribution. The stationary bootstrap from Session 2 can show the distribution.

Add the last function to `edgelab/risk.py`:

```python
def drawdown_distribution(returns, n_days, n_paths=2000, seed=None):
    paths = wealth_paths(bootstrap_returns(returns, n_days, n_paths, seed=seed))
    return np.array([max_drawdown(pd.Series(p)) for p in paths])
```

`test_drawdowns_of_a_series_that_only_rises_are_zero` checks the edge case: a series that only rises has no drawdown on any path.

Run Step 5. It simulates 2,000 eleven-year histories from SPY's own days. The output is similar to the following:

```
Realized maximum drawdown, 2015 to 2025: -0.3372
5%    -0.4740
25%   -0.3678
50%   -0.3095
75%   -0.2515
95%   -0.1876
Name: bootstrapped 11-year maximum drawdowns, dtype: float64
Share of paths with a deeper drawdown: 0.3625
```

The realized drawdown was ordinary. In 36.25% of the simulated decades, the drawdown was deeper. The median was −30.95%, and 1 decade in 20 fell by 47.40% or more.

These paths reuse 2015 to 2025, so they include the 2020 crash but not 2008, when SPY fell more than 50%. Treat −47% as a floor for planning, not a worst case. Session 30 replays 2008 directly.

## What this means for the account

The draft memo at the end of this module needs a VaR, an ES and a stress result for each way of sizing the portfolio. This session settles how to produce them:

- **Report ES alongside VaR,** at 97.5% or 99%. VaR says how often. ES says how much.
- **Use a forecast that scales with current volatility.** The 500-day historical VaR failed its backtest in exactly the years it mattered.
- **State the horizon.** SPY's monthly risk was smaller than √21 times its daily risk in this decade. That gap is weak evidence, so neither scaling is safe without saying which you used.
- **Plan for a drawdown worse than the one you saw.** The account's −34% was a typical decade's drawdown, not a bad one.

## Exercises

1. Rerun Step 3 with a 250-day window for historical simulation. Does a shorter memory fix the clustering, or only change which years fail?
2. Change the filtered forecast's refit interval from 21 days to 63 and to 5. How much do the breach count and the p-values move? What does that say about how much the parameters matter compared with the daily volatility update?
3. Compute the 97.5% ES forecast with filtered historical simulation. Write `filtered_es` by averaging the standardized shocks beyond their 2.5% quantile.
4. Repeat Step 5 for Candidate B, using its monthly returns and 119-month paths. How does B's drawdown distribution compare with SPY's?
5. Before you run it, predict whether Step 2 on SPY's 2015 to 2019 returns alone shows the same variance ratio. Then run it.

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 17: VaR and ES, their backtests, the square-root-of-time test and drawdown distributions"
```

## Check your understanding

1. A strategy's 99% one-day VaR is 2%. A manager says the strategy cannot lose more than 2% on a normal day. What is wrong with that reading?

    <details><summary>Answer</summary>

    VaR is a frequency, not a cap. It says the loss exceeds 2% on about 1 day in 100, and nothing about how far. The expected shortfall answers that. For SPY, the 99% ES was 4.68% against a VaR of 3.22%, and the worst day lost 10.94%.

    </details>

1. A VaR forecast has exactly the expected number of breaches, and Kupiec's test does not reject it. Why might it still be a bad forecast?

    <details><summary>Answer</summary>

    The breaches may cluster. Kupiec's test only counts them. If they all fall in a few weeks, the forecast was wrong in exactly the periods when losses were largest. Christoffersen's test checks whether a breach makes the next one more likely. The 500-day historical VaR failed it.

    </details>

1. SPY's monthly returns had negative autocorrelation in this decade, and Lo's correction raised the annual Sharpe ratio from 0.79 to 1.04. Why not report 1.04?

    <details><summary>Answer</summary>

    The autocorrelation is weakly measured. The variance-ratio tests did not reject independence at any horizon, with p-values from 0.20 to 0.40, and much of the effect comes from the crash and recovery of 2020. Report both figures with that caveat.

    </details>

## Summary

- Over 2015 to 2025, SPY's one-day 99% VaR was 3.22% from history and 2.55% from a normal model. Its 99% ES was 4.68%. The normal model is close at 95% and badly short at 99%.
- SPY's 97.5% ES of 3.49% exceeded its 99% VaR of 3.22%. For normal returns, the two are nearly equal.
- SPY's annualized volatility was 17.83% from daily returns and 14.42% from monthly returns, a variance ratio of 0.65. The tests did not reject √T scaling, with p-values of 0.20 to 0.40.
- A 500-day historical VaR forecast was breached 38 times against 22.65 expected, with clustered breaches. Both tests rejected it. A filtered historical simulation with GJR-GARCH was breached 30 times, and passed both.
- Candidate B's monthly returns were close to normal: skew −0.16, kurtosis 3.56, 95% monthly VaR 2.33% and ES 3.19%.
- The account's realized drawdown of −33.72% was ordinary: 36.25% of 2,000 bootstrapped decades fell further. One in twenty fell by 47.40% or more.

## Next session

In Session 18, you model risk across assets. You fit GARCH and GJR-GARCH models to SPY and test their forecasts against what followed. You estimate the covariance of Candidate B's five ETFs with shrinkage, see whether correlations rise in sell-offs, and attribute the account's risk to factors.
