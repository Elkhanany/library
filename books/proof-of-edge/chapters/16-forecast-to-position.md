# Session 16: From forecast to position

In this session, you turn forecasts into positions. Module II produced signals and Module III judged them, but a signal is not yet a trade. Session 0 quoted a Jane Street talk on this point: a model that makes predictions is "halfway done" until its predictions become trades. You estimate volatility with an exponentially weighted average. You hold SPY at a target volatility, and pay for the borrowing that sometimes takes. You add a buffer that stops small trades. Then you scale Candidate B's forecast the way Robert Carver does, and compare a long-or-short position with a continuous one.

The question for the account: *how large should each position be, and how often should it change?*

## Objectives

- Estimate daily volatility with an exponentially weighted moving average.
- Hold an asset at a target volatility, and charge the borrowing when its weight exceeds 1.
- Cut trading with a buffer around the target position.
- Scale a raw forecast to an average absolute value of 10, using only past data.
- Compare a long-or-short position with a continuous one, after costs.
- Log a new variant of a shortlisted candidate as a trial, and state what evidence it would need.

## Before you begin

- Complete Session 15.
- Allow about 2 hours.
- You create `edgelab/positions.py`.
- The notebook is `notebooks/s16_positions.py`.

## A position is a forecast times a risk budget

Robert Carver's *Systematic Trading* (2015) separates two questions that are easy to blur. How strongly do you believe in a trade? And how much risk is one unit of belief worth? His answer writes a position as a product:

position = capital × (target volatility / asset volatility) × (forecast / 10)

The middle term sizes the position so that it carries the target volatility. A calm asset gets a large position and a wild one a small position, so each contributes the same risk. The last term scales by conviction. Forecasts are scaled so that their average absolute value is 10, so an average forecast holds exactly the target risk. Forecasts are capped at ±20, so no position carries more than twice the average risk.

The formula needs a volatility forecast for tomorrow, made today. It also needs a rule for how often to trade, because every change in the asset's volatility changes the position.

## Volatility, exponentially weighted

The **exponentially weighted moving average** (EWMA) of squared returns gives recent days more weight than old ones:

σ²_t = λ × σ²_(t−1) + (1 − λ) × r²_t

J.P. Morgan's RiskMetrics (1996) set λ = 0.94 for daily data. pandas describes the same weights by a span s, with λ = 1 − 2/(s + 1). A span of 32 days gives λ = 0.939. Each day's estimate uses returns up to and including that day, so it is known at the close.

Create `edgelab/positions.py` and start it with the volatility estimate and a position held at a target volatility:

```python
import numpy as np
import pandas as pd


def ewma_vol(returns, span=32, periods=252):
    return np.sqrt((returns ** 2).ewm(span=span, min_periods=span).mean() * periods)


def vol_targeted(returns, target_vol, rf=0.0, span=32, max_leverage=2.0, periods=252):
    vol = ewma_vol(returns, span, periods)
    # The weight is set at the previous close, so it earns only the next day's return.
    weight = (target_vol / vol).clip(upper=max_leverage).shift(1)
    rf = rf.reindex(returns.index).fillna(0.0) if isinstance(rf, pd.Series) else rf
    out = weight * returns + (1 - weight) * rf
    keep = weight.notna()
    return out[keep].rename("vol_targeted"), weight[keep].rename("weight")
```

The rest of the capital, 1 − weight, earns the risk-free rate. When the weight is above 1, that term is negative: the account borrows the difference and pays the risk-free rate on it. A real broker charges more than the T-bill rate, so this is the cheapest borrowing could be.

Read `test_vol_target_is_hit_when_volatility_changes`. It simulates 20 years of returns whose volatility switches between 10% and 40% a year, every year. Unmanaged, their volatility is above 25%. The test requires the targeted series to realize 15% within a tenth. It also requires every year after the first to land between 11% and 20%. `test_financing_is_charged_above_full_weight` builds a case where the weight sits at its cap of 2, and requires the return to be twice the asset's minus one unit of the risk-free rate.

Run Step 1. It estimates SPY's volatility every day. The output is similar to the following:

```
median    0.1278
lowest    0.0469
highest   0.8080
Name: EWMA volatility, dtype: float64
Highest on 2020-03-24   lowest on 2017-11-14
Realized volatility over the whole window: 0.1779
```

SPY's volatility ranged from 4.69% a year in November 2017 to 80.80% in March 2020. The median day's estimate was 12.78%, well below the 17.79% of the whole window. Volatility spends most days low and a few days very high, and the few high days dominate the full-sample number.

## SPY at a target volatility

Before you run the next step, write two predictions in your journal. Does SPY held at a 15% target earn a higher or lower Sharpe ratio than SPY itself? Is its average weight above or below 1?

Run Step 2. It holds SPY at 15%, with its cash earning, and its borrowing paying, the French daily risk-free rate. The weights start once the estimate has 32 days of data. The output is similar to the following:

```
2015-02-20 to 2025-12-31, 2733 days
            realized volatility  Sharpe  growth a year  max drawdown  mean weight  share of days above 1  \
SPY                      0.1782  0.6814         0.1340       -0.3372       1.0000                 0.0000   
SPY at 15%               0.1562  0.7133         0.1268       -0.2022       1.1875                 0.6282   

            turnover a year  
SPY                  0.0000  
SPY at 15%           8.4758  
Financing paid, a year: 0.0049
Weight at the low of March 2020: 0.1958
```

The targeted account realized 15.62%, close to its target. The EWMA estimate reacts to a spike only after it starts, so the first days of each spike run above target.

The weight averaged 1.19 and was above 1 on 62.82% of days. That follows from Step 1: on the median day, volatility was 12.78%, so reaching 15% took a weight of 1.17. The account borrowed most of the time, and paid 0.49% a year for it. On March 23, 2020, the low of the crash, it held 0.20 of its capital in SPY. It had sold as volatility rose.

The result: a maximum drawdown of 20.22% instead of 33.72%, and a Sharpe ratio of 0.71 instead of 0.68. Growth was lower, 12.68% a year against 13.40%. Part of the gap is the financing. Part is that the account was underweight in the volatile weeks that held some of the largest rebounds, such as April 2020.

A Sharpe ratio 0.03 higher over 11 years is not evidence of an edge. Session 4 put SPY's own standard error at about 0.3. Moreira and Muir (2017) reported that volatility-managed versions of many factors earned higher Sharpe ratios. Cederburg and colleagues (2020) then tested 103 strategies, and found that most of those gains did not reach an investor who had to choose the scaling in real time. SPY at a target volatility is in this workshop as a simple alternative for the dossier, chosen in the plan before this run, not as a candidate. Its 15% target, a round number below SPY's long-run volatility, and its 32-day span, from RiskMetrics, were set before this run.

## A buffer around the target

SPY at 15% traded 8.48 times its capital a year. Most of those trades were small adjustments as the volatility estimate drifted. A **buffer** ignores them: the position changes only when the target leaves a band around the current position, and then only to the band's near edge. Large changes are still followed. Small ones cost nothing.

Add the buffer and a turnover measure to `edgelab/positions.py`:

```python
def buffered(target, width):
    out = np.empty(len(target))
    position = np.nan
    for i, t in enumerate(target.to_numpy(float)):
        if np.isnan(t):
            out[i] = position
            continue
        if np.isnan(position):
            position = t
        elif t > position + width:
            position = t - width
        elif t < position - width:
            position = t + width
        out[i] = position
    return pd.Series(out, index=target.index, name=target.name)


def turnover(weights, periods=252):
    frame = weights.to_frame() if isinstance(weights, pd.Series) else weights
    return float(frame.diff().abs().sum(axis=1).iloc[1:].mean() * periods)
```

`buffered` loops over the days, because each day's position depends on the last one. A vectorized formula cannot express that. `test_buffer_stays_near_the_target_and_trades_less` requires the held position to stay within the width of the target, and turnover to fall by more than half on a random target.

Run Step 3. It applies buffers of four widths to the weights from Step 2. The output is similar to the following:

```
       realized volatility  Sharpe  turnover a year
±0.00               0.1562  0.7133           8.4758
±0.05               0.1560  0.7022           4.4777
±0.10               0.1581  0.6973           3.3008
±0.20               0.1636  0.6895           2.1052
```

A buffer of ±0.10 cut turnover from 8.48 to 3.30 times capital a year, 61% less. Realized volatility rose from 15.62% to 15.81%, because the position follows the target more loosely. For SPY, which costs about a basis point to trade, the saving is small. For a strategy that trades expensive assets, the same buffer can decide whether it survives its costs.

The row with no buffer has a known answer: it must reproduce Step 2 exactly. The first version of this step did not. It shifted the weights forward a second time, so the unbuffered row showed a volatility of 15.99% and a Sharpe ratio of 0.66. The weights from `vol_targeted` already apply to the day they earn, and shifting them again traded on two-day-old information. A zero-width row that must match the original is a cheap test to put inside any notebook.

## Scale a forecast

Candidate B holds +1 or −1 of each asset's target risk: the sign of its 12-month return. A continuous version holds more when the trend is strong and less when it is weak. Its raw forecast is the 12-month return divided by the asset's annualized volatility: the trend measured in units of risk.

To make that forecast average 10 in absolute value, divide by its typical size and multiply by 10. The typical size must come from the past only. A scalar computed from the whole sample would use the size of next year's forecasts to set today's position. The scalar on each date is therefore 10 divided by the mean absolute forecast up to that date, pooled across the five ETFs.

Add forecast scaling and the continuous trend sleeve to `edgelab/positions.py`. Everything except the forecast matches Session 8's `tsmom`:

```python
def scale_forecast(raw, target=10.0, cap=20.0):
    frame = raw.to_frame() if isinstance(raw, pd.Series) else raw
    absolute = frame.abs()
    total = absolute.sum(axis=1).cumsum()
    count = absolute.notna().sum(axis=1).cumsum()
    scalar = target / (total / count)
    scaled = frame.mul(scalar, axis=0).clip(-cap, cap)
    return scaled.iloc[:, 0] if isinstance(raw, pd.Series) else scaled


def continuous_trend(prices, lookback=12, vol_target=0.10, max_leverage=2.0, rf=None, cap=20.0):
    from .signals import month_end

    daily = prices.pct_change()
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    past = monthly_px.pct_change(lookback)
    vol = daily.rolling(252).std().resample("ME").last() * np.sqrt(252)
    forecast = scale_forecast((past / vol).where(past.notna() & vol.notna()), cap=cap)
    raw = forecast / 10.0 * (vol_target / vol) / prices.shape[1]
    gross = raw.abs().sum(axis=1)
    weights = raw.mul(np.minimum(1.0, max_leverage / gross), axis=0)
    returns = (weights.shift(1) * monthly).sum(axis=1, min_count=1)
    valid = weights.shift(1).notna().all(axis=1)
    return returns[valid].rename("continuous trend"), weights.dropna(how="any")
```

A forecast of 10 holds what Candidate B's +1 holds, and a forecast of 20 twice as much.

Two tests check the scaling. `test_scaled_forecast_uses_no_future_data` multiplies every forecast after day 300 by 50, and requires the first 300 scaled values to be unchanged. `test_scaled_forecast_averages_ten_and_is_capped` has a story. Its first version required the capped forecasts to average 10, and it failed at 9.35. The cap trims the largest forecasts, so the capped average falls a little below 10. The test now requires the uncapped forecasts to average 10, and the capped ones to land between 9 and 10.

## Candidate B, a sign or a continuous position

Run Step 4. It runs both versions of the sleeve over the same months, charges 5 basis points per dollar traded, and compares them. The output is similar to the following:

```
               mean over cash, a year  Sharpe  Sharpe after 5 bps  turnover a year  mean gross exposure
B, sign                        0.0078  0.1560              0.1351           2.1000               0.6877
B, continuous                  0.0286  0.4387              0.4178           2.7523               0.6962
Months: 119, from 2016-02-29   correlation: 0.8739
```

The continuous version earned 2.86% a year over cash, against 0.78%, with a Sharpe ratio of 0.44 against 0.16. It traded 31% more, and still kept a Sharpe ratio of 0.42 after costs. The two are correlated 0.87, so they mostly hold the same positions. One plausible reason for the gap is that the continuous version holds small positions when trends are weak, where the sign rule takes a full position either way. A plausible reason is cheap. Module III is how you test one.

That is the situation Module III warned about. The continuous version was built after the sign rule's results on these same months were known. It is one more trial, run on the design window. Run Step 5 to log it. The output is the following:

```
Trials in Session 12's registry: 28   logged here: 1   project total: 29
```

The reference lab keeps one registry file per session, so that each notebook's output is the same on every rerun. In your own project, log every trial to one registry, and its count is the project's count.

By Session 13's rule, the continuous version replaces the shortlisted B only if it passes the same three conditions:

1. A positive alpha over the passive twin on data it was not designed on, which means 2007 to 2014.
2. A positive alpha with no hindsight in its parameters, by walk-forward selection.
3. A posterior probability of at least 0.8, after costs, that its edge over the twin is positive, on all the data.

It should also be deflated as the best of 29 trials, not judged as one. Until those tests run, the shortlist holds the sign rule. The continuous version goes in the registry and the journal. Exercise 1 runs the first condition.

## What the result means for the account

The account now has a sizing tool. SPY at a target volatility is one of the dossier's three simple alternatives, and Session 20 uses `vol_targeted` to build it. The shortlist is unchanged: Candidate B, the sign rule, beside SPY. Session 19 decides how much of each to hold.

## Exercises

1. Run `continuous_trend` on 2007 to 2014, as Session 13's Step 2 did for the sign rule. Does the continuous version's alpha over the passive twin stay positive before the design window? Write your prediction first.
2. Change the EWMA span to 16 and to 64 days in Step 2. How do realized volatility and turnover change? Which span gets closest to the 15% target?
3. Target 10% and 20% instead of 15%. How do the mean weight and the financing cost change?
4. Charge 1 basis point per dollar traded in Step 3. Which buffer width gives the highest Sharpe ratio after costs?
5. Print the weight for every day from February 18 to April 30, 2020. How many trading days after the first large fall did the weight drop below 0.5?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 16: EWMA volatility, volatility targeting, buffering and forecast scaling"
```

## Check your understanding

1. SPY's volatility over the window was 17.79%. Why did a 15% target still hold a weight above 1 on most days?

    <details><summary>Answer</summary>

    Volatility is skewed. On most days it was low, with a median estimate of 12.78%, and on a few days it was very high. The weight is above 1 on the many calm days and far below 1 on the few wild ones. The full-sample number is dominated by the wild days.

    </details>

1. Why must the forecast scalar use only data up to each date?

    <details><summary>Answer</summary>

    A scalar computed from the whole sample uses the size of future forecasts to scale today's. If later forecasts are larger, today's scaled forecast shrinks, and so does today's position. That is look-ahead, and it changes the trades a backtest makes.

    </details>

1. The continuous version of Candidate B had a Sharpe ratio of 0.44 against 0.16. Why does it not replace B on the shortlist?

    <details><summary>Answer</summary>

    It was built after B's results on the same months were known, so its result is in-sample. It is one more trial, the 29th. It must pass the same out-of-sample, walk-forward and posterior conditions as B did, and be deflated for the search, before it can replace anything.

    </details>

## Summary

- SPY's EWMA volatility ranged from 4.69% to 80.80% a year, with a median of 12.78%, against 17.79% for the whole window.
- Held at a 15% target, SPY realized 15.62%. Its maximum drawdown fell from 33.72% to 20.22%, and its Sharpe ratio rose from 0.68 to 0.71, within any reasonable error.
- The targeted weight averaged 1.19 and exceeded 1 on 62.82% of days, so the account paid 0.49% a year for borrowing.
- A buffer of ±0.10 cut turnover from 8.48 to 3.30 times capital a year, for a rise in realized volatility from 15.62% to 15.81%.
- A continuous version of Candidate B had a Sharpe ratio of 0.44 against the sign rule's 0.16, on the design window. It is the project's 29th trial, and it stays off the shortlist until it passes Session 13's rule.

## Next session

In Session 17, you measure what can go wrong. You adjust a Sharpe ratio for autocorrelation, and test whether risk scales with the square root of time. Then you compute value at risk and expected shortfall, and backtest value at risk with the Kupiec test.
