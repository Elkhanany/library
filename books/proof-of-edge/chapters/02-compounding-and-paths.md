# Session 2: Compounding, distributions and path dependence

In this session, you take the account's daily returns apart. You measure how far the average daily return overstates the growth you actually got. Then you see that cost multiply under leverage. You count the account's extreme days and compare the count with the bell curve. Then you generate 2,000 possible ten-year histories of the same account, two ways, and read the spread.

The question for the account: *what does one $100,000 position in SPY actually risk, beyond its average?*

## Objectives

- Separate the arithmetic mean return, the compound growth rate and the volatility drag between them.
- Show that a daily-reset leveraged fund loses growth in proportion to the square of its leverage.
- Measure fat tails against the normal distribution, and fit a Student-t distribution with SciPy.
- Simulate many histories with a model (geometric Brownian motion) and by resampling real days with arch's stationary bootstrap.
- Read a distribution of outcomes by its percentiles, not its mean.

## Before you begin

- Complete Session 1. Your `edgelab` package has `data`, `ledger` and `returns`.
- Allow about 2 hours.
- You add one function to `edgelab/returns.py` and create `edgelab/simulate.py`.
- The notebook is `notebooks/s02_compounding.py`.

## Why the average return is not the growth rate

Suppose a position gains 10% one day and loses 10% the next. The average daily return is zero. The position is down 1%, because 1.10 × 0.90 = 0.99. The loss comes from volatility alone.

The general result follows from a Taylor expansion of the log return. For a small daily return r:

ln(1 + r) ≈ r − r²/2

Take the expectation. With a daily mean μ_d and variance σ_d², the expected log return is about μ_d − (σ_d² + μ_d²)/2. The μ_d² term is tiny for daily data, so:

g ≈ μ − σ²/2

Here g is the annual compound (log) growth rate, μ the annual arithmetic mean return and σ the annual volatility. The gap σ²/2 is the **volatility drag**. You pay it whether or not the average return is positive.

## Measure the drag on the account

Add this function to `edgelab/returns.py`:

```python
def growth_decomposition(returns, periods=252):
    mu = float(returns.mean() * periods)
    sigma = float(returns.std(ddof=1) * np.sqrt(periods))
    g = float(np.log1p(returns).mean() * periods)
    return {"arithmetic": mu, "volatility": sigma, "log_growth": g,
            "approximation": mu - sigma ** 2 / 2, "drag": mu - g}
```

The function measures the log growth directly, as the mean of ln(1 + r). It also computes the approximation, so you can check one against the other.

To measure the account, run Step 1 of the notebook:

```python
from edgelab import data, simulate
from edgelab import returns as R

spy = data.load_prices("SPY")
r = R.simple_returns(spy["adj_close"])
print(pd.Series(R.growth_decomposition(r)))
print("CAGR from prices:", f"{R.cagr(spy['adj_close']):.4f}")
```

The output is similar to the following:

```
arithmetic      0.1422
volatility      0.1779
log_growth      0.1263
approximation   0.1264
drag            0.0159
CAGR from prices: 0.1343
```

The average day, scaled to a year, earned 14.22%. The account grew at a log rate of 12.63% a year. The 1.59-point gap is the drag. The approximation μ − σ²/2 lands within 0.01 points of the measured growth.

The CAGR of 13.43% is the same growth in different units. A log growth of 12.63% a year compounds to e^0.1263 − 1 = 13.46% a year. The last few hundredths come from counting by trading days in one formula and calendar days in the other.

## See the drag under leverage

A daily-reset leveraged fund multiplies each day's return by L. Its mean rises by L, but its variance rises by L², so:

g_L ≈ L·μ − L²·σ²/2

At 2× leverage the mean doubles and the drag quadruples. At 3×, the mean triples and the drag rises ninefold. The growth rate peaks at L = μ/σ² and then falls. Session 20 shows that this peak is the Kelly leverage, and why you should stay well below it.

Write `edgelab/simulate.py` and start it with the leverage function:

```python
import numpy as np
import pandas as pd
from arch.bootstrap import StationaryBootstrap, optimal_block_length


def leveraged(returns, leverage, annual_cost=0.0, periods=252):
    return leverage * returns - annual_cost / periods
```

To compare 1×, 2× and 3× versions of the account, run Step 2. The output is similar to the following:

```
    arithmetic  log_growth   drag  max_drawdown
1x      0.1422      0.1263 0.0159      -0.3372
2x      0.2844      0.2205 0.0639      -0.5876
3x      0.4266      0.2818 0.1447      -0.7613
```

The arithmetic mean triples at 3×. The growth rate rises from 12.63% to only 28.18%, because the drag rises from 1.59 to 14.47 points, which is 9.1 times as much. The maximum drawdown reaches 76%.

These leveraged series pay nothing for borrowing or fees, with `annual_cost` left at zero. A real leveraged ETF pays both, so it grows more slowly than this.

## Count the extreme days

The bell curve, or normal distribution, says how often a return should land a given number of standard deviations from its mean. Real returns land far out much more often. That property is called fat tails.

To count the account's extreme days, run Step 3:

```python
from scipy import stats as st

z = (r - r.mean()) / r.std(ddof=1)
n = len(z)
tails = pd.DataFrame({
    "observed": [(z.abs() > k).sum() for k in (3, 4, 5)],
    "normal expects": [n * 2 * st.norm.sf(k) for k in (3, 4, 5)],
}, index=["beyond 3 sd", "beyond 4 sd", "beyond 5 sd"])
print(tails)
print("skew:", f"{st.skew(r):.3f}", " excess kurtosis:", f"{st.kurtosis(r):.2f}")
df_t, loc_t, scale_t = st.t.fit(r)
print("Student-t degrees of freedom:", f"{df_t:.2f}")
```

The output is similar to the following:

```
             observed  normal expects
beyond 3 sd        39          7.4649
beyond 4 sd        19          0.1751
beyond 5 sd        10          0.0016
skew: -0.312  excess kurtosis: 14.14
Student-t degrees of freedom: 2.69
```

In 2,765 trading days, the normal distribution expects about 7 days beyond 3 standard deviations. The account had 39. It expects one day beyond 5 standard deviations about every 7,000 years of trading. The account had 10 in 11 years.

The excess kurtosis of 14.14 measures the same thing in one number; the normal distribution has 0. A fitted Student-t distribution needs only 2.69 degrees of freedom to match these tails. With fewer than 4 degrees of freedom, a Student-t distribution has no finite kurtosis at all.

The negative skew of −0.31 says the largest moves lean downward. You already know this pattern from selling puts.

## Simulate ten years, two ways

One history is one sample. To see what else could have happened with the same kind of returns, generate many.

The first way uses a model. Geometric Brownian motion (GBM) draws each day's log return from a normal distribution, with the account's mean and volatility. It is the controlled world: thin tails and no volatility clustering.

The second way resamples real days. A plain bootstrap draws days at random, which breaks up calm and turbulent stretches. The **stationary bootstrap** draws blocks of consecutive days, with random block lengths, so a crisis stays a crisis. The arch library implements it, and also estimates a suitable average block length for your data.

Add these functions to `edgelab/simulate.py`:

```python
def gbm_returns(mu, sigma, n_days, n_paths, seed=None, periods=252):
    rng = np.random.default_rng(seed)
    dt = 1.0 / periods
    log = ((mu - 0.5 * sigma ** 2) * dt
           + sigma * np.sqrt(dt) * rng.standard_normal((n_paths, n_days)))
    return np.expm1(log)


def block_size(returns):
    estimate = float(optimal_block_length(returns.to_numpy())["stationary"].iloc[0])
    return max(1.0, estimate)


def bootstrap_returns(returns, n_days, n_paths, seed=None, block=None):
    data = returns.to_numpy()
    if n_days > len(data):
        raise ValueError(f"n_days ({n_days}) is longer than the data ({len(data)}).")
    bs = StationaryBootstrap(block or block_size(returns), data, seed=seed)
    out = np.empty((n_paths, n_days))
    for i, (pos, _) in enumerate(bs.bootstrap(n_paths)):
        out[i] = pos[0][:n_days]
    return out


def wealth_paths(returns, start=1.0):
    growth = np.cumprod(1 + returns, axis=1)
    return start * np.hstack([np.ones((returns.shape[0], 1)), growth])
```

The `max(1.0, ...)` in `block_size` is there because a test caught a real edge case. For data with no autocorrelation, arch's estimate can fall below 1, and the bootstrap then refuses it. The test `test_bootstrap_draws_only_real_days` fails without the guard. That is what tests are for: they find the cases you did not think of before a client, or your own money, finds them.

To run the tests for this session, run:

```bash
pytest tests/test_simulate.py
```

One test is worth reading. `test_gbm_growth_is_mu_minus_half_variance` simulates 4,000 years of GBM and checks that the measured growth matches μ − σ²/2. It is the same known-answer habit as in Session 1, applied to a model.

To simulate 2,000 ten-year histories each way, starting from $100,000, run Step 4. The output is similar to the following:

```
Block length chosen by arch: 14.9 days
        bootstrap          GBM
mean 397,183.7358 424,458.5961
5%   157,501.9737 138,071.1849
50%  354,919.4883 368,522.4173
95%  773,652.9064 900,168.3773
Share of paths below $100,000 after 10 years:
bootstrap   0.0075
GBM         0.0125
```

## Read the distribution, not the average

Four things stand out:

- **The mean is not the typical outcome.** In the bootstrap, the mean ending value is $397,184 and the median is $354,919. A few very good paths pull the mean up. Half of all investors in this simulation end below $354,919.
- **The spread is wide.** The middle 90% of paths ends between $157,502 and $773,653: a factor of almost 5 from the same strategy and the same kind of returns.
- **The two methods disagree in the tails.** GBM's 95th percentile is $900,168 against the bootstrap's $773,653. GBM treats each day as independent and normal, while the bootstrap keeps the real decade's clusters and crashes.
- **The bootstrap is not a forecast.** It resamples 2015 to 2025, a decade in which the account compounded at 13.4% a year. Every path inherits that decade's average. A bootstrap cannot show you a future that is better or worse on average than its sample. It shows you how luck spreads around that sample.

The last point is the one practitioners repeat most often. A simulation answers "what if the next decade looked like this one, reshuffled?" It does not answer "what will the next decade look like?"

## Exercises

1. Set `annual_cost` to 0.01 in Step 2, about what a leveraged ETF charges in fees, and rerun. How much growth does 3× leverage keep?
2. Find the leverage that maximizes `log_growth` for the account by trying values from 1 to 6. Compare it with μ/σ² from Step 1. Why do they differ slightly?
3. Change the bootstrap seed three times. How much do the 5th and 95th percentiles move? That movement is the simulation's own sampling error.
4. Rerun Step 4 with `block=1`, which turns the stationary bootstrap into a plain one. Which percentile changes most, and why?

## Commit your work

```bash
git add edgelab tests notebooks
git commit -m "Session 2: growth decomposition, leverage and simulated paths"
```

## Check your understanding

1. A position's annualized mean return is 14.22% and its volatility 17.79%. About what does it compound at?

    <details><summary>Answer</summary>

    μ − σ²/2 = 0.1422 − 0.1779²/2 = 0.1422 − 0.0158 = 12.64% a year in log terms.

    </details>

1. A fund triples its daily exposure. By how much does its volatility drag grow?

    <details><summary>Answer</summary>

    By L² = 9 times, while its mean return only triples.

    </details>

1. Why can a bootstrap of 2015 to 2025 not forecast the next decade?

    <details><summary>Answer</summary>

    Every path it draws is built from that decade's days, so every path inherits that decade's average. It shows how luck spreads around the sample, not a different future.

    </details>

## Summary

- Growth is the mean log return, about μ − σ²/2. For the account, 14.22% average became 12.63% growth.
- Leverage multiplies the mean by L and the drag by L². At 3×, the drag was 14.47 points a year, with a 76% drawdown, before any borrowing cost.
- The account had 10 days beyond 5 standard deviations in 11 years. The normal distribution expects one about every 7,000 years.
- Ten-year outcomes for the same account span a factor of almost 5 between the 5th and 95th percentiles.
- A bootstrap shows how luck spreads around its sample. It does not forecast.

## Next session

In Session 3, you ask how much of a return is the market, and how much is left over. You run your first factor regressions with statsmodels on SPY, Eli Lilly and a put-selling index. You see how a model's choice of factors decides what it calls alpha.
