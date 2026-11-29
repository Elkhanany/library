# Session 8: Technical signals as time-series features

In this session, you treat technical analysis as statistics. A moving average becomes a filter with a measurable lag. The question of whether prices trend or revert becomes a variance-ratio test. Then you build two candidates from past prices alone: Candidate B, a trend sleeve across five ETFs, and Candidate C, a weekly reversal across nine sector ETFs.

The question for the account: *do past prices improve a forecast enough to trade on, after costs?*

## Objectives

- Show that a simple moving average lags a trend by (n − 1)/2 periods, and match TA-Lib exactly.
- Test SPY for a random walk with the Lo–MacKinlay variance ratio in arch.
- Build a time-series momentum sleeve that cannot use information from its own holding period.
- Build a cross-sectional reversal strategy and charge it for every dollar it trades.

## Before you begin

- Complete Session 7.
- Allow about 2 to 3 hours.
- You create `edgelab/signals.py`.
- The notebook is `notebooks/s08_signals.py`.

## Every indicator is a function of past prices

A technical indicator takes the prices up to today and returns a number. That makes it a feature, in the statistical sense, and it can be tested like one: does today's value help predict tomorrow's return? Patterns that cannot be written down as such a function cannot be tested, and this workshop does not use them.

Two hypotheses cover most technical trading:

- **Trend (momentum).** Assets that have risen keep rising for a while. Tobias Moskowitz, Yao Hua Ooi and Lasse Pedersen (2012) documented **time-series momentum**: an asset's own past 12-month return predicts its next month's return, across dozens of futures markets.
- **Reversal.** Assets that have just risen sharply fall back over the next days or weeks. Narasimhan Jegadeesh (1990) and Bruce Lehmann (1990) documented this **short-term reversal** in individual stocks, ranked against each other.

The first compares an asset with its own past. The second compares assets with each other. They are different constructions, at different horizons, and both can be true at once.

## Write the module

Create `edgelab/signals.py`. Start with the filter and the test:

```python
import numpy as np
import pandas as pd

TREND_UNIVERSE = ["SPY", "EFA", "TLT", "GLD", "DBC"]
SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]


def sma(prices, n):
    return prices.rolling(n).mean()


def sma_lag(n):
    return (n - 1) / 2


def variance_ratio(log_prices, lags):
    from arch.unitroot import VarianceRatio

    vr = VarianceRatio(log_prices.dropna().to_numpy(), lags=lags)
    return {"lags": lags, "ratio": float(vr.vr), "stat": float(vr.stat), "pvalue": float(vr.pvalue)}


def month_end(prices):
    return prices.resample("ME").last()
```

A simple moving average of n prices is centered (n − 1)/2 periods in the past. On a straight-line trend, it sits exactly that far behind. A 200-day average lags by 99.5 days. Smoothing and lag are the same thing seen twice: a longer window removes more noise and responds later.

The **variance ratio** compares the variance of k-day returns with k times the variance of one-day returns. For a random walk, the two are equal and the ratio is 1. Above 1 means returns tend to continue (trend); below 1 means they tend to reverse. Andrew Lo and Craig MacKinlay (1988) gave the test, and arch implements it with standard errors robust to changing volatility. The test takes log prices, not returns.

## Check the filter and the test

To run the tests for this session, run:

```bash
pytest tests/test_signals.py
```

Three tests check the tools before you use them:

- `test_sma_lags_a_ramp_by_half_its_window` checks the lag formula on a straight line for three window lengths.
- `test_sma_matches_talib` compares your function with TA-Lib, the reference library for indicators, on 300 random prices.
- `test_variance_ratio_sees_mean_reversion` runs the test on a simulated random walk, where the ratio must be near 1, and on a mean-reverting series, where it must be well below 1.

To repeat the TA-Lib check on SPY's 200-day average and print the lags, run Step 1 of the notebook. The output is similar to the following:

```
Largest gap between edgelab and TA-Lib: 0.00e+00
10     4.5000
50    24.5000
200   99.5000
Name: lag in days, dtype: float64
```

Your function and TA-Lib agree exactly. That is a known-answer test against a library, the reverse of Session 1, where the library was the reference.

## Test SPY for a random walk

To run the variance-ratio test on SPY at five horizons, run Step 2. The output is similar to the following:

```
      ratio    stat  pvalue
lags
2    0.8810 -2.2178  0.0266
5    0.8492 -1.2852  0.1987
10   0.8109 -1.0922  0.2747
20   0.7963 -0.8625  0.3884
60   0.6246 -1.1184  0.2634
```

Every ratio is below 1, so SPY's daily returns leaned toward reversal, not trend, from 2015 to 2025. Only the two-day ratio is significant at 5%, with a p-value of 0.027. At longer horizons the ratios fall further, but the robust standard errors widen faster. The test cannot tell those ratios from 1.

So there is weak evidence of short-horizon reversal in the index, and no evidence of trend in it at these horizons. That does not rule out trend in other assets, or at the 12-month horizon, which is what Candidate B uses.

## Build Candidate B: time-series momentum

The rule, once a month:

1. Take five ETFs, covering US stocks, international stocks, long Treasuries, gold and commodities. For each, look at its return over the past 12 months.
1. Go long if that return is positive, short if it is negative.
1. Size each position to 10% annual volatility, measured on the past 12 months of daily returns, and divide by the number of assets.
1. Cap the total exposure at 2 times capital.
1. Hold until the next month end.

Add the function to `edgelab/signals.py`:

```python
def tsmom(prices, lookback=12, vol_target=0.10, max_leverage=2.0, rf=None):
    daily = prices.pct_change()
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    past = monthly_px.pct_change(lookback)
    vol = daily.rolling(252).std().resample("ME").last() * np.sqrt(252)
    raw = np.sign(past) * (vol_target / vol) / prices.shape[1]
    gross = raw.abs().sum(axis=1)
    weights = raw.mul(np.minimum(1.0, max_leverage / gross), axis=0)
    returns = (weights.shift(1) * monthly).sum(axis=1, min_count=1)
    valid = weights.shift(1).notna().all(axis=1)
    return returns[valid].rename("trend"), weights.dropna(how="any")
```

The line that matters most is `weights.shift(1)`. Weights are computed from prices up to each month end, then shifted forward one month, so they earn only the following month's return. Without the shift, each month's position would be chosen knowing that month's return. That is look-ahead bias, a common bug in backtests. `test_tsmom_does_not_look_ahead` checks for it: it rewrites the last 30 days of prices and confirms that every earlier weight is unchanged.

The `rf` argument makes each position earn its asset's return over cash. A long-short sleeve sits beside a portfolio that would otherwise hold that cash, so its contribution is the excess return. The first version of this function left `rf` out, and then subtracted the full cash rate from a sleeve that was partly short, with average gross exposure of 69%. That understated the sleeve. Subtracting cash asset by asset is the correct comparison.

To run the sleeve, run Step 3:

```python
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, weights = SG.tsmom(etfs, rf=ff_m["rf"])
```

The output is similar to the following:

```
Months: 119 from 2016-02-29 to 2025-12-31
mean excess return (annual)    0.0078
volatility                     0.0498
Sharpe                         0.1560
max drawdown                  -0.1392
correlation with SPY           0.0619
average gross exposure         0.6877
dtype: float64
               SPY   trend
date
2018-12-31 -0.0880 -0.0197
2020-02-29 -0.0792 -0.0090
2020-03-31 -0.1249 -0.0082
2022-04-30 -0.0878 -0.0059
2022-06-30 -0.0825  0.0170
2022-09-30 -0.0924  0.0271
```

The sleeve starts in February 2016, because the first year of data is needed to measure 12-month returns. Over 119 months it earned 0.78% a year over cash, with 4.98% volatility: a Sharpe ratio of 0.16. On its own, that is weak, and its t-statistic, 0.16 × √9.9, is about 0.5.

The case for Candidate B is not its standalone return. Its correlation with SPY is 0.06. In SPY's six worst months, it lost far less than SPY, and it gained in two of them, both in 2022, when stocks and bonds fell together. A sleeve with low correlation and small losses in bad months can improve a portfolio's growth even with a low Sharpe ratio. Sessions 17 to 19 measure that properly, and Session 13 tests whether the edge is real.

## Build Candidate C: weekly sector reversal

The rule, every Friday:

1. Compute each of nine sector ETFs' return over the week.
1. Subtract the average of the nine.
1. Hold the negative of that difference: buy the laggards, sell the leaders.
1. Scale so that the long side and the short side are each 100% of capital.

Because the long and short sides are equal, the strategy needs no net capital, and the cash rate cancels. Add the function to `edgelab/signals.py`:

```python
def reversal(prices, cost_bps=0.0):
    weekly = prices.resample("W-FRI").last().pct_change()
    demeaned = weekly.sub(weekly.mean(axis=1), axis=0)
    weights = -demeaned.div(demeaned.abs().sum(axis=1), axis=0) * 2
    gross = (weights.shift(1) * weekly).sum(axis=1, min_count=1)
    turnover = weights.diff().abs().sum(axis=1)
    net = gross - turnover.shift(1) * cost_bps / 10_000
    valid = weights.shift(1).notna().all(axis=1) & weights.shift(2).notna().all(axis=1)
    return net[valid].rename("reversal"), turnover[valid]
```

**Turnover** is the total change in weights, the fraction of capital traded each week. A cost in basis points (hundredths of a percent) is charged on every dollar traded. `test_reversal_costs_scale_with_turnover` confirms that the cost the function charges equals turnover times the rate.

To run it at four cost levels, run Step 4. The output is similar to the following:

```
        mean (annual)  volatility  Sharpe  t-statistic
0 bps         -0.0162      0.1635 -0.0991      -0.3288
2 bps         -0.0447      0.1635 -0.2732      -0.9062
5 bps         -0.0874      0.1635 -0.5343      -1.7722
10 bps        -0.1585      0.1635 -0.9694      -3.2150
Average weekly turnover: 2.74  weeks: 572
```

Candidate C lost money before any cost: −1.62% a year over 572 weeks. It trades 274% of its capital every week, so each basis point of cost takes another 1.4 points a year. At 10 basis points, the loss is significant, with a t-statistic of −3.2.

Candidate C stops here. A strategy that loses before costs gives validation nothing to confirm, and Session 13 does not test it. It still earns its place in the workshop: it is the clearest example of how turnover multiplies costs, and Session 11 returns to it.

## Exercises

1. Change the trend lookback from 12 months to 3 and to 6. Record every result in your journal, then count how many variants you have tried. Session 12 asks for that count.
2. Add a ninth sector ETF, XLC, which started trading in 2018. What does `dropna()` in Step 4 do to the sample, and why does that matter?
3. Run the variance-ratio test on TLT and GLD. Which assets trend at 60 days, if any?
4. Rerun Candidate B with `vol_target=0.40`, the level Moskowitz, Ooi and Pedersen used per asset. How do the Sharpe ratio and the maximum drawdown change?

## Commit your work

```bash
git add edgelab tests notebooks
git commit -m "Session 8: filters, variance ratios, Candidates B and C"
```

## Check your understanding

1. How far does a 50-day simple moving average lag a straight-line trend?

    <details><summary>Answer</summary>

    (50 − 1) / 2 = 24.5 days.

    </details>

1. Why does `tsmom` shift its weights forward one month before they earn returns?

    <details><summary>Answer</summary>

    So that each position earns only returns after the decision that set it. Without the shift, the backtest would choose positions knowing the month's return.

    </details>

1. Candidate C lost money before costs. Why reject it rather than send it to validation?

    <details><summary>Answer</summary>

    Validation can only confirm or remove an edge, and there is no edge to confirm. Costs would make the result worse.

    </details>

## Summary

- A technical indicator is a function of past prices, and it is tested like any feature. A simple moving average lags a trend by (n − 1)/2 periods.
- SPY's variance ratios were all below 1. Only the two-day ratio was significant, with a p-value of 0.027.
- Candidate B earned 0.78% a year over cash, with a Sharpe ratio of 0.16 and a correlation of 0.06 with SPY. Its case rests on diversification, which Session 13 and Module IV test.
- Candidate C lost 1.62% a year before costs and turned over 274% of capital a week. It is rejected.
- Shifting weights one period forward is what keeps a backtest from seeing its own future. A test checks it.

## Next session

In Session 9, you test Candidate D: a pairs trade between Eli Lilly and Novo Nordisk. You learn why two prices can be highly correlated and still drift apart for good, and test whether these two did.
