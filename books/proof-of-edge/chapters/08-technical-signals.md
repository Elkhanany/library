# Session 8: Technical signals as time-series features

In this session, you treat technical analysis as statistics. A moving average becomes a filter with a measurable lag. The question of whether prices trend or revert becomes a variance-ratio test. Then you build two candidates from past prices alone: Candidate B, a trend sleeve across five ETFs, and Candidate C, a weekly reversal across nine sector ETFs. You compare Candidate B with its passive twin, the same ETFs held long, and test its signal as a feature: does it predict the next month's return?

The question for the account: *do past prices improve a forecast enough to trade on, after costs?*

## Objectives

- Show that a simple moving average lags a trend by (n − 1)/2 periods, and match TA-Lib exactly.
- Test SPY for a random walk with the Lo–MacKinlay variance ratio in arch.
- Build a time-series momentum sleeve that cannot use information from its own holding period, with tests that fail if it does.
- Compare a strategy with its passive twin, not only with cash.
- Test a signal as a feature, with a pooled predictive regression and standard errors clustered by month.
- Build a cross-sectional reversal strategy and charge it for every dollar it trades.

## Before you begin

- Complete Session 7.
- Allow about 3 hours.
- You create `edgelab/signals.py`.
- The notebook is `notebooks/s08_signals.py`.

## Every indicator is a function of past prices

A technical indicator takes the prices up to today and returns a number. That makes it a feature, in the statistical sense, and it can be tested like one: does today's value help predict tomorrow's return? Patterns that cannot be written down as such a function cannot be tested, and this workshop does not use them.

Two hypotheses cover most technical trading:

- **Trend (momentum).** Assets that have risen keep rising for a while. Tobias Moskowitz, Yao Hua Ooi and Lasse Pedersen (2012) documented **time-series momentum**: an asset's own past 12-month return predicts its next month's return, across dozens of futures markets.
- **Reversal.** Assets that have just risen sharply fall back over the next days or weeks. Narasimhan Jegadeesh (1990) and Bruce Lehmann (1990) documented this **short-term reversal** in individual stocks, ranked against each other. Whole industries behave differently: Tobias Moskowitz and Mark Grinblatt (1999) found that industry returns continue at the one-month horizon instead of reversing.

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
def tsmom(prices, lookback=12, vol_target=0.10, max_leverage=2.0, rf=None, long_only=False):
    daily = prices.pct_change()
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    past = monthly_px.pct_change(lookback)
    vol = daily.rolling(252).std().resample("ME").last() * np.sqrt(252)
    direction = 1.0 if long_only else np.sign(past)
    raw = direction * (vol_target / vol) / prices.shape[1]
    raw = raw.where(past.notna())
    gross = raw.abs().sum(axis=1)
    weights = raw.mul(np.minimum(1.0, max_leverage / gross), axis=0)
    returns = (weights.shift(1) * monthly).sum(axis=1, min_count=1)
    valid = weights.shift(1).notna().all(axis=1)
    return returns[valid].rename("trend"), weights.dropna(how="any")
```

The line that matters most is `weights.shift(1)`. Weights are computed from prices up to each month end, then shifted forward one month, so they earn only the following month's return. Without the shift, each month's position would be chosen knowing that month's return. That is look-ahead bias, a common bug in backtests.

Two kinds of test guard against it. The workshop first had only one. `test_tsmom_does_not_look_ahead` checks the weights: it rewrites the last 30 days of prices and confirms that every earlier weight is unchanged. A weight built only from past prices can still be paired with the wrong month's return, and that test cannot see it. A review of this workshop deleted the shift from `tsmom` and from `reversal`, and every test still passed. On real data, the broken sleeve showed a Sharpe ratio of 1.67 instead of 0.16. Three tests now check the pairing itself:

- `test_tsmom_earns_last_months_weights` requires the last month's return to equal the previous month's weights times the last month's returns.
- `test_tsmom_cannot_trade_a_jump_it_has_not_seen` plants a 60% jump in an asset the sleeve is short. The jump turns the asset's 12-month return positive. The sleeve must still lose that month, because it was short when the jump happened.
- `test_reversal_cannot_trade_a_week_it_has_not_seen` runs the reversal rule on random walks. A rule that saw each week's return before trading it would sell every winner and lose every week. The correct rule's average return must be indistinguishable from zero.

Each test fails when the shift is deleted.

The `long_only` argument builds the sleeve's **passive twin**: the same five ETFs and the same volatility scaling, always long. The line `raw.where(past.notna())` keeps the twin out of the market during the first year, as the signal is, so the two start on the same month. The difference between the two sleeves is what the trend signal itself adds.

The `rf` argument makes each position earn its asset's return over cash. A long-short sleeve sits beside a portfolio that would otherwise hold that cash, so its contribution is the excess return. The first version of this function left `rf` out, and then subtracted the full cash rate from a sleeve that was partly short, with average gross exposure of 69%. That understated the sleeve. Subtracting cash asset by asset is the correct comparison.

Before you run the sleeve, write two predictions in your journal. What Sharpe ratio does it earn from 2016 to 2025? Does it beat its passive twin?

To run the sleeve and its twin, run Step 3:

```python
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, weights = SG.tsmom(etfs, rf=ff_m["rf"])
passive, _ = SG.tsmom(etfs, rf=ff_m["rf"], long_only=True)
```

The output is similar to the following:

```
Months: 119 from 2016-02-29 to 2025-12-31
                     mean excess return (annual)  volatility  Sharpe  max drawdown  correlation with SPY
trend (Candidate B)                       0.0078      0.0498  0.1560       -0.1392                0.0619
passive                                   0.0425      0.0595  0.7153       -0.1063                0.7543
Trend sleeve exposure, average gross: 0.69  average net: 0.23
               SPY   trend  passive
date
2018-12-31 -0.0880 -0.0197  -0.0044
2020-02-29 -0.0792 -0.0090  -0.0292
2020-03-31 -0.1249 -0.0082  -0.0582
2022-04-30 -0.0878 -0.0059  -0.0310
2022-06-30 -0.0825  0.0170  -0.0297
2022-09-30 -0.0924  0.0271  -0.0384
```

The sleeve starts in February 2016, because the first year of data is needed to measure 12-month returns. Over 119 months it earned 0.78% a year over cash, with 4.98% volatility: a Sharpe ratio of 0.16. Its t-statistic, 0.16 × √9.9, is about 0.5.

Against cash, that looks like a small, unproven edge. Against its passive twin, it looks worse. Holding the same five ETFs long, with the same volatility scaling, earned 4.25% a year over cash, a Sharpe ratio of 0.72. The trend sleeve was long on average, with net exposure of 0.23, so cash flattered it. Over this decade, switching between long and short cost about 3.5 points a year against simply holding.

The sleeve's case is the other columns. Its correlation with SPY is 0.06, against 0.75 for the twin. In SPY's six worst months, the trend sleeve did better than the twin in five. It gained in two of them, both in 2022, when stocks and bonds fell together and the twin lost 3% to 4% each time. That is the behavior the literature describes: trend following has tended to do well in long sell-offs, which Brian Hurst, Yao Hua Ooi and Lasse Pedersen (2017) traced back a century. Sessions 17 to 19 measure what that is worth to the account.

## Test the signal as a feature

A strategy's return mixes the signal with its sizing, its costs and its exposure. The cleaner question is whether the signal predicts. Treat each asset in each month as one observation: the signal known at the previous month end, and the return that followed. Then regress the return on the signal.

The five assets in one month share the same shocks, so their rows are not independent observations. Clustering the standard errors by month counts each month once, which is the honest sample size.

Add the feature table and the regression to `edgelab/signals.py`:

```python
def trend_feature(prices, lookback=12, vol_target=0.10, rf=None):
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    vol = prices.pct_change().rolling(252).std().resample("ME").last() * np.sqrt(252)
    signal = np.sign(monthly_px.pct_change(lookback)).shift(1)
    scaled = monthly * (vol_target / vol).shift(1)
    table = pd.DataFrame({"signal": signal.stack(), "next_return": scaled.stack()}).dropna()
    table.index.names = ["date", "asset"]
    return table


def feature_regression(table):
    import statsmodels.api as sm

    months = pd.factorize(table.index.get_level_values("date"))[0]
    X = sm.add_constant(table["signal"])
    return sm.OLS(table["next_return"], X).fit(cov_type="cluster", cov_kwds={"groups": months})
```

`next_return` is the month's excess return of a position sized to 10% volatility at the previous month end. `test_trend_feature_pairs_each_signal_with_the_next_month` checks that each row's signal is the one known before its return. `test_feature_regression_recovers_a_planted_slope` checks the regression on a table where the answer is 0.01.

Step 4 runs the feature test. It then regresses the trend sleeve on its passive twin, and on the five factors plus momentum. The output is similar to the following:

```
Rows: 595  months: 119
        estimate  t-statistic
const     0.0037       2.2318
signal   -0.0005      -0.3388

Next month's return of a 10%-volatility position, annualized:
signal
after a fall   0.0497
after a rise   0.0387
Name: next_return, dtype: float64

Trend sleeve against its passive twin
                estimate  t_stat  ci_low  ci_high
alpha (annual)   -0.0025 -0.1644 -0.0326   0.0275
passive           0.2419  1.6991 -0.0371   0.5209

Trend sleeve against five factors and cross-sectional momentum
                estimate  t_stat  ci_low  ci_high
alpha (annual)   -0.0022 -0.1417 -0.0324   0.0281
mkt_rf            0.0814  1.8324 -0.0057   0.1684
mom               0.1752  4.5302  0.0994   0.2510
Momentum factor: mean (annual) 0.0221  correlation with the trend sleeve 0.315
```

Read the results in order:

- **The signal did not predict.** Across 595 asset-months, the slope on the signal is slightly negative, with a t-statistic of −0.34. A position earned 4.97% a year after a fall and 3.87% after a rise. The assets earned a premium whatever the signal said: the constant, with a t-statistic of 2.23, is the passive premium.
- **Against its twin, the sleeve has no alpha.** Its alpha is −0.25% a year, with a t-statistic of −0.16, and its beta to the twin is only 0.24.
- **It is related to cross-sectional momentum, but it is not the same.** The French momentum factor buys the stocks with the best returns over the past 12 months, skipping the most recent month. It sells the stocks with the worst. Narasimhan Jegadeesh and Sheridan Titman (1993) documented that effect. It ranks stocks against each other, while time-series momentum compares each asset with its own past. The sleeve loads 0.18 on that factor, with a t-statistic of 4.53, and the two correlate at 0.32. After it and the five factors, no alpha is left.

So the design window gives Candidate B weak evidence. Its signal did not predict, its twin beat it, and its only distinctive result is its behavior in sell-offs. It still goes to Module III, for two reasons. The hypothesis comes from the literature, which documents it over a century, not from this decade's data. And the workshop has not yet used the decade before 2015, including the 2008 crisis. Session 13 tests it there.

State Candidate B for Module III in full:

- **Hypothesis.** Twelve-month time-series momentum across the five ETFs earns a premium over cash, beats its passive twin, and loses less in sell-offs.
- **Data.** Daily adjusted closes from Yahoo, public on each close.
- **Benchmarks.** Cash, and the passive twin.
- **Rejected if** its posterior probability of a positive edge, under Session 13's rule, falls below the rule's threshold.

## Build Candidate C: weekly sector reversal

Candidate C tests an extension of the reversal literature, not the literature itself. Jegadeesh and Lehmann studied single stocks. Candidate C applies their rule to sector ETFs, where Moskowitz and Grinblatt found continuation instead. Rejecting Candidate C therefore says nothing about reversal in single stocks.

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

Before you run it, write in your journal whether you expect the rule to make money before costs. To run it at four cost levels, run Step 5. The output is similar to the following:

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
2. Add a tenth sector ETF, XLC, which started trading in 2018. What does `dropna()` in Step 5 do to the sample, and why does that matter?
3. Run the variance-ratio test on TLT and GLD. Which assets trend at 60 days, if any?
4. Rerun Candidate B with `vol_target=0.40`, the level Moskowitz, Ooi and Pedersen used per asset. How do the Sharpe ratio and the maximum drawdown change?
5. Run the feature test of Step 4 with `lookback=1`, `3` and `6`. Does any lookback's signal predict, with a t-statistic above 2? Add each run to your journal's count of variants.

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 8: filters, variance ratios, Candidates B and C"
```

## Check your understanding

1. Candidate B earned a Sharpe ratio of 0.16 and its passive twin 0.72. Why compare with the twin and not only with cash?

    <details><summary>Answer</summary>

    The trend sleeve was long on average, so part of its return came from simply holding the assets. Cash credits that holding to the signal. The twin removes it, and shows what the signal itself added: nothing, over this decade.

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
- Candidate B earned 0.78% a year over cash, a Sharpe ratio of 0.16, with a correlation of 0.06 with SPY. Its passive twin earned 4.25% a year, a Sharpe ratio of 0.72.
- As a feature, the 12-month trend signal did not predict the next month's return: a t-statistic of −0.34 over 595 asset-months, clustered by month. Against its twin, the sleeve's alpha was −0.25% a year.
- Candidate B did better than its twin in five of SPY's six worst months. Its case rests on that, and on a century of published evidence. Session 13 tests it on data from before 2015.
- Candidate C lost 1.62% a year before costs and turned over 274% of capital a week. It is rejected.
- Shifting weights one period forward is what keeps a backtest from seeing its own future. Without it, the trend sleeve's Sharpe ratio rose from 0.16 to 1.67. Three tests now fail if the shift is deleted.

## Next session

In Session 9, you test Candidate D: a pairs trade between Eli Lilly and Novo Nordisk. You learn why two prices can be highly correlated and still drift apart for good, and test whether these two did.
