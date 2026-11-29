# Session 3: Beta, factors and alpha

In this session, you run your first factor regressions with statsmodels. You check the method on SPY, where you know what the answer must be. Then you ask how much of Eli Lilly's 2015 to 2025 return was the market and known factors, and how much was left over. Finally, you test a put-selling index, the institutional version of a strategy you already trade. A straight-line model mismeasures it, and a model with curvature splits its return into the premium it collects and the cost of large moves.

The question for the account: *if a candidate beats SPY, is that skill, or exposure you could buy more cheaply?*

## Objectives

- Load the Fama–French factors and the risk-free rate from the Kenneth R. French Data Library.
- Fit a regression with Newey–West standard errors in statsmodels, and read its alpha, betas, t-statistics and intervals.
- Validate the method on a case with a known answer.
- Split a stock's variance into the part the market explains and the part it does not.
- Detect an option-like payoff with the Treynor–Mazuy regression.

## Before you begin

- Complete Session 2.
- Allow about 2 hours.
- You add `load_factors` to `edgelab/data.py` and create `edgelab/factors.py`.
- The notebook is `notebooks/s03_beta_alpha.py`.

## The model behind alpha

A factor model writes an asset's excess return, its return above the risk-free rate, as a sum of exposures to factor returns plus what is left:

r_t − rf_t = α + β₁·f₁,t + β₂·f₂,t + … + ε_t

Each **beta** is a sensitivity: how much the asset moves per unit move in that factor. The intercept **alpha** is the average return the factors do not explain. The residual ε_t is the day-to-day noise around the fit.

The smallest model has one factor: the market's excess return. That is the capital asset pricing model (CAPM). Eugene Fama and Kenneth French added factors for size (SMB, small minus big), value (HML, high minus low book-to-market), profitability (RMW, robust minus weak) and investment (CMA, conservative minus aggressive). Momentum (often written MOM or UMD) is a sixth that many practitioners add. Each factor is the return of a long–short portfolio, published daily in the French data library.

Alpha is defined only relative to the factors in the model. Add a factor that explains part of the return, and alpha shrinks. That is why every alpha in this workshop names its model.

## Why Newey–West standard errors

Ordinary least squares (OLS) standard errors assume the residuals have constant variance and no correlation over time. Daily returns break both assumptions: volatility clusters, as Session 2 showed. Under those conditions the OLS standard errors are usually too small, and the t-statistics too large.

The Newey–West estimator corrects the standard errors. statsmodels calls it HAC, short for heteroskedasticity and autocorrelation consistent. It does not change the coefficients. You set how many lags of autocorrelation to allow. A rule of thumb from Newey and West (1994) is floor(4 × (T/100)^(2/9)) lags for T observations: 8 for the 2,765 trading days in this window. This workshop uses 5 lags for daily data, a trading week, and 3 for monthly data. Exercise 3 shows how much the choice matters.

## Load the factors

Add this function to `edgelab/data.py`. The pandas-datareader library knows the French library's file names. The library publishes percentages, so the function divides by 100.

```python
FACTOR_NAMES = {"Mkt-RF": "mkt_rf", "SMB": "smb", "HML": "hml", "RMW": "rmw",
                "CMA": "cma", "RF": "rf", "Mom": "mom"}


def load_factors(start=START, end=END, momentum=True, refresh=False):
    path = cache_dir() / f"ff5{'_mom' if momentum else ''}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import pandas_datareader.data as web

    ff = web.DataReader("F-F_Research_Data_5_Factors_2x3_daily", "famafrench",
                        start=start, end=end)[0]
    if momentum:
        mom = web.DataReader("F-F_Momentum_Factor_daily", "famafrench",
                             start=start, end=end)[0]
        mom.columns = [c.strip() for c in mom.columns]
        ff = ff.join(mom, how="inner")
    factors = (ff / 100.0).rename(columns=FACTOR_NAMES)
    idx = factors.index
    if isinstance(idx, pd.PeriodIndex):
        idx = idx.to_timestamp()
    factors.index = pd.DatetimeIndex(idx, name="date")
    factors.to_csv(path)
    return factors
```

The `PeriodIndex` lines exist because the first version of this function failed. The reader returns its dates as periods, which do not join with the price data's timestamps. Converting them is the fix. When a library hands you an unfamiliar type, convert it at the boundary of your code, once, and keep the rest of the code simple.

## Write the regression

Create `edgelab/factors.py`:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

CAPM = ["mkt_rf"]
FF3 = ["mkt_rf", "smb", "hml"]
FF5 = ["mkt_rf", "smb", "hml", "rmw", "cma"]
FF5_MOM = FF5 + ["mom"]


def to_monthly(returns):
    return (1 + returns).resample("ME").prod() - 1


def factor_regression(returns, factors, model=CAPM, hac_lags=5, zero_cost=False):
    df = factors.join(returns.rename("ret"), how="inner").dropna()
    # A long-short spread costs nothing to hold, so it is already an excess return.
    y = df["ret"] if zero_cost else df["ret"] - df["rf"]
    X = sm.add_constant(df[model])
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})


def summarize(results, periods=252):
    ci = results.conf_int()
    table = pd.DataFrame({"estimate": results.params, "t_stat": results.tvalues,
                          "ci_low": ci[0], "ci_high": ci[1]})
    table.loc["const", ["estimate", "ci_low", "ci_high"]] *= periods
    table = table.rename(index={"const": "alpha (annual)"})
    table.attrs["r_squared"] = results.rsquared
    table.attrs["n"] = int(results.nobs)
    return table
```

The regression is three lines. Everything else is bookkeeping: aligning dates, subtracting the risk-free rate, and annualizing the daily alpha by multiplying by 252. The betas are not annualized, because they are ratios.

The `zero_cost` argument is for a long–short spread, such as the most profitable stocks minus the least profitable. A spread costs nothing to hold: the short side pays for the long side. Its return is already an excess return, so subtracting the risk-free rate again would charge it twice. Session 7 regresses spreads with `zero_cost=True`. The test `test_zero_cost_spread_is_not_charged_the_risk_free_rate` checks that a spread equal to the profitability factor gets an alpha of exactly zero.

To test the module, run:

```bash
pytest tests/test_factors.py
```

`test_recovers_known_alpha_and_beta` builds a return series with a known alpha and known betas, plus noise. It checks that the regression recovers them within their intervals. A regression you have not tested on data where you know the truth is a regression you are trusting on faith.

## Check the method on SPY

Before you regress anything interesting, regress something whose answer you know. SPY holds the S&P 500: about 500 large US companies, chosen by an index committee. Its beta to the market should be close to 1, and its alpha close to zero, less its 0.09% annual fee.

To run the check, run Step 1 of the notebook:

```python
from edgelab import data, factors as F
from edgelab import returns as R

ff = data.load_factors()
ret = {t: R.simple_returns(data.load_prices(t)["adj_close"]) for t in ["SPY", "LLY", "XBI"]}
spy_capm = F.summarize(F.factor_regression(ret["SPY"], ff, F.CAPM))
print(spy_capm)
```

The output is similar to the following:

```
                estimate   t_stat  ci_low  ci_high
alpha (annual)    0.0032   0.6665 -0.0063   0.0128
mkt_rf            0.9642 173.7659  0.9533   0.9751
R-squared: 0.9897  n: 2765
```

The market explains 98.97% of SPY's daily variance. The alpha is 0.32% a year with a t-statistic of 0.67, and its interval runs from −0.63% to +1.28%: indistinguishable from zero. The method passes.

The beta of 0.964 is not exactly 1, and the interval excludes 1. The French market factor holds every US-listed stock in the CRSP database, weighted by market value. SPY holds only the large companies in the S&P 500, which move slightly less than the whole market. The beta is reporting a real difference between two portfolios, not an error.

## Regress Eli Lilly on one factor, then six

Eli Lilly (LLY) is the company that Module II studies through its financial statements. Over this window, demand for its diabetes and obesity drugs, led by tirzepatide, drove a large rise in its share price.

To regress it, run Step 2. The output is similar to the following:

```
LLY, CAPM  (R-squared 0.166)
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.2094  2.5546  0.0487   0.3700
mkt_rf            0.6485 18.1976  0.5786   0.7183

LLY, FF5 + momentum  (R-squared 0.204)
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.1935  2.4177  0.0366   0.3504
mkt_rf            0.7341 18.6017  0.6567   0.8114
smb              -0.3240 -5.0847 -0.4489  -0.1991
hml              -0.2263 -3.5999 -0.3496  -0.1031
rmw               0.0151  0.2021 -0.1317   0.1620
cma               0.5192  4.5283  0.2945   0.7439
mom               0.0542  1.3933 -0.0220   0.1304
```

Read the six-factor table one line at a time:

- **Market beta 0.73.** Lilly moved about three quarters as much as the market on an average day.
- **SMB −0.32.** It behaves like a large company, which it is.
- **HML −0.23.** It behaves like a growth stock rather than a value stock.
- **CMA +0.52.** It loads on conservative investment.
- **RMW and momentum** have intervals that include zero.
- **Alpha 19.35% a year**, with a t-statistic of 2.42 and an interval from 3.66% to 35.04%.

Adding five factors cut alpha by only 1.6 points, from 20.94% to 19.35%. Lilly's run was mostly not a factor tilt. The interval is very wide, though: it is consistent with an alpha of 4% and with one of 35%.

There is a larger problem, and it is not in the table. This workshop chose Lilly after seeing how its decade went. A t-statistic assumes you picked the stock before you saw the result. You did not, so the number overstates the evidence. Session 4 puts a size on that problem, and Session 12 builds the tests that handle it.

## Split variance into market and the rest

Add this function to `edgelab/factors.py`. R-squared is the share of variance the factors explain. The residual's standard deviation is the daily volatility they leave unexplained.

```python
def variance_split(results):
    explained = float(results.rsquared)
    return {"systematic": explained, "idiosyncratic": 1 - explained,
            "residual_vol_daily": float(np.sqrt(results.mse_resid))}
```

To compare how much of each holding is the market, run Step 3. The output is similar to the following:

```
SPY {'systematic': 0.9897, 'idiosyncratic': 0.0103, 'residual_vol_daily': 0.0011}
LLY {'systematic': 0.1661, 'idiosyncratic': 0.8339, 'residual_vol_daily': 0.0168}
XBI {'systematic': 0.437, 'idiosyncratic': 0.563, 'residual_vol_daily': 0.0156}
```

The market explains 99% of SPY's daily variance, 44% of the biotech ETF XBI's, and 17% of Lilly's. For a single stock, most of the risk is the company's own. Diversification removes that part, as Session 18 shows, which is why markets do not pay a premium for bearing it.

## Watch a linear model mismeasure a short put

The Cboe S&P 500 PutWrite Index (PUT) sells one-month at-the-money put options on the S&P 500 every month. It holds Treasury bills to cover them. It is a published, rules-based version of selling puts.

A short put does not move in a straight line with the market. It gains a fixed premium when the market rises, and loses more and more as the market falls further. A straight-line regression cannot describe that shape, so it blends the premium and the shape into its alpha and beta.

In 1966, Jack Treynor and Kay Mazuy added the squared market return as a second factor. They wanted to detect fund managers who timed the market. The same term measures any payoff with curvature:

r − rf = α + β·(r_m − rf) + γ·(r_m − rf)² + ε

A negative γ means the payoff is concave: it gives up more in large moves, in either direction, than a straight line predicts. Add this function to `edgelab/factors.py`:

```python
def treynor_mazuy(returns, factors, hac_lags=3):
    df = factors.join(returns.rename("ret"), how="inner").dropna().copy()
    df["mkt_rf_sq"] = df["mkt_rf"] ** 2
    y = df["ret"] - df["rf"]
    X = sm.add_constant(df[["mkt_rf", "mkt_rf_sq"]])
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})
```

Before you run the next step, write in your journal whether you expect the put-selling index to show a positive alpha against the market, and why.

To compare the two models on monthly returns, run Step 4. The output is similar to the following:

```
PUT index, CAPM, monthly
                estimate  t_stat  ci_low  ci_high
alpha (annual)   -0.0047 -0.2377 -0.0432   0.0338
mkt_rf            0.5478 12.3407  0.4608   0.6348

PUT index, Treynor–Mazuy, monthly
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0380  2.4725  0.0079   0.0681
mkt_rf            0.5550 13.4405  0.4741   0.6360
mkt_rf_sq        -1.7356 -2.7167 -2.9878  -0.4834
```

The CAPM reports no alpha: −0.47% a year, with a t-statistic of −0.24. The Treynor–Mazuy model separates two things the CAPM had netted together:

- An intercept of 3.80% a year, with a t-statistic of 2.47. It is what the index earned, over its market exposure, in a month when the market did not move: the premium collected for selling the puts.
- A curvature coefficient of −1.74, with a t-statistic of −2.72. The index loses extra in large market moves, in either direction.

The intercept alone is not what the index earned. To see the whole account, multiply each coefficient by the average of its factor. The three terms then add up to the index's mean excess return. Step 4 prints them:

```
Where the index's excess return came from, a year
intercept: premium at a flat market       0.0380
beta x mean market excess                 0.0658
curvature x mean squared market excess   -0.0435
sum: mean excess return                   0.0602
```

The index earned 6.02% a year over cash. Of that, 6.58% was ordinary market exposure, which a cheaper mix of SPY and Treasury bills would also have earned. The premium added 3.80%. The curvature cost 4.35%: that is the realized cost of being short gamma, paid in the months with large moves. Premium and curvature cost together come to −0.55% a year, close to the CAPM alpha of −0.47%.

So in this decade, selling puts collected a real premium and paid it back in large moves. Net of its market exposure, it earned about nothing. That is the variance risk premium you already trade, seen from the inside. The premium is measurable, and whether it survives depends on how many large moves the sample contains. A calmer decade would show a positive CAPM alpha for the same strategy, and a more violent one a negative alpha. The CAPM number tells you which decade you sampled. The two Treynor–Mazuy terms tell you what the strategy is: a premium paid for bearing crash-shaped risk.

## Exercises

1. Regress XBI on the six-factor model. Which factor loading surprises you, and what would explain it?
2. Rerun the Lilly regression on 2015 to 2019 only, then on 2020 to 2025, by slicing the returns. Does the alpha survive in both halves?
3. Rerun Step 1's regression three ways and compare the t-statistics. First, use plain OLS errors, with `sm.OLS(y, X).fit()`. Second, use White's errors, which allow changing variance but no autocorrelation, with `hac_lags=0`. Third, use Newey–West with the rule-of-thumb 8 lags. Which choice moves the market beta's t-statistic most? Which moves the alpha's?
4. Regress Novo Nordisk (NVO) on the six-factor model. Compare its loadings with Lilly's. Session 9 tests whether the two move together closely enough to trade as a pair.
5. A beta is an estimate from one window, and it moves. Estimate Lilly's CAPM beta over rolling 252-day windows with `RollingOLS` from `statsmodels.regression.rolling`. How far does it range around the full-sample 0.65? Session 6 needs a beta measured before one date: which window would you trust?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 3: factor regressions, Newey-West errors and Treynor-Mazuy"
```

## Check your understanding

1. SPY's beta to the French market factor is 0.964, with an R-squared of 0.99. Why is it not exactly 1?

    <details><summary>Answer</summary>

    The French market factor holds every US-listed stock in CRSP, including small companies. SPY holds only the large companies in the S&P 500. The beta reports a real difference between two portfolios.

    </details>

1. Adding five factors barely changed Lilly's alpha. What does that tell you, and what does it not?

    <details><summary>Answer</summary>

    It says Lilly's run was not mostly a factor tilt. It does not show that the alpha was skill, or that it continues: the interval is wide, and Lilly was chosen after its decade was known.

    </details>

1. How can a put-selling index show no CAPM alpha and still collect a premium?

    <details><summary>Answer</summary>

    A straight-line model nets the premium and the cost of the short put's curvature into one alpha. The Treynor–Mazuy model separates them: a premium of 3.80% a year at a flat market, and a curvature cost of 4.35% a year paid in large moves. In this decade the two nearly cancelled.

    </details>

## Summary

- Alpha is the intercept of a regression on a stated set of factors. Change the factors and alpha changes.
- Validate a method on a known case first. SPY's beta to the market was 0.964, with 99% of its variance explained and no alpha.
- Lilly's six-factor alpha was 19.35% a year, with an interval from 3.66% to 35.04%. It was chosen in hindsight, so its t-statistic overstates the evidence.
- Most of a single stock's risk is its own. The market explained 17% of Lilly's daily variance.
- A short-put strategy needs a model with curvature. Measured that way, the PUT index collected a premium of 3.80% a year and paid 4.35% a year in large moves. Net of its market exposure, it earned about nothing this decade.

## Next session

In Session 4, you put numbers on uncertainty. You compute expected value per trade, the standard error of a Sharpe ratio two ways, and how many years Lilly's alpha would need to be proven. You also see the best Sharpe ratio that 200 strategies with no edge produce.
