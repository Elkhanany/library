# Session 7: Fundamental factors

In this session, you move from one company to a rule. You test whether ranking every US stock by operating profitability separates higher returns from lower ones. You measure the long-short factor that rule produces and ask what explains it. Then you set up Candidate A, a tilt toward the most profitable companies, and compare it with the account.

The question for the account: *does a rule that buys profitable companies add anything SPY does not already give you?*

## Objectives

- Explain why testing a stock-selection rule needs data on every company, as it was known at the time.
- Load portfolios sorted on operating profitability from the Kenneth R. French Data Library.
- Measure a long-short factor, and regress it on the CAPM, three-factor and five-factor models.
- Compute an information coefficient with alphalens-reloaded, on data with a planted answer.
- State Candidate A's case, and the test it faces in Session 13.

## Before you begin

- Complete Session 6.
- Allow about 2 hours.
- You create `edgelab/factor_research.py`.
- The notebook is `notebooks/s07_factors.py`.

## Why a rule needs every company

A **fundamental factor** ranks companies by a measurement from their accounts, such as profitability or book-to-market, and holds the top group against the bottom group. Testing one correctly needs three things:

- **Every company that existed at each date**, including those later delisted, merged or bankrupt. Testing on today's companies only tests the survivors.
- **The accounts as known at the time.** A ranking on March 31 can use only statements filed by March 31.
- **Many companies**, so the ranking is not one stock's story.

yfinance meets none of the three. It covers companies trading today, and it has no history of when each statement became public. The French library meets all three. It builds its portfolios from CRSP, which includes delisted stocks, and Compustat accounting data. It forms them each June using accounts from the fiscal year that ended in the previous calendar year, so those accounts had been public for months. Its portfolio returns are the honest free source for this session.

## The model behind Candidate A

**Operating profitability** (OP), as Fama and French define it, is revenue minus cost of goods sold, selling, general and administrative expenses, and interest expense, divided by book equity. Robert Novy-Marx (2013) showed that companies with higher gross profitability earned higher average returns. In 2015, Fama and French added a profitability factor, RMW (robust minus weak), to their model.

Candidate A takes the most direct form of that idea: hold the value-weighted portfolio of the most profitable fifth of US stocks instead of, or beside, SPY. The question is whether it earns more than its exposures to the market and the known factors explain.

## Write the module

Create `edgelab/factor_research.py`:

```python
import pandas as pd

SORTS = {"operating profitability": "Portfolios_Formed_on_OP",
         "investment": "Portfolios_Formed_on_INV",
         "book-to-market": "Portfolios_Formed_on_BE-ME"}
QUINTILES = ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]


def load_sorted_portfolios(sort="operating profitability", start=None, end=None,
                           weighting="value", refresh=False):
    from . import END, START
    from .data import cache_dir

    start, end = start or START, end or END
    path = cache_dir() / f"sorted_{SORTS[sort]}_{weighting}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import pandas_datareader.data as web

    tables = web.DataReader(SORTS[sort], "famafrench", start=start, end=end)
    df = tables[0 if weighting == "value" else 1][QUINTILES] / 100.0
    idx = df.index.to_timestamp(how="end").normalize() if isinstance(df.index, pd.PeriodIndex) else df.index
    df.index = pd.DatetimeIndex(idx, name="date")
    df.to_csv(path)
    return df


def spread(portfolios):
    return (portfolios["Hi 20"] - portfolios["Lo 20"]).rename("high minus low")


def monotonic_share(portfolios):
    means = portfolios[QUINTILES].mean().to_numpy()
    return float((means[1:] > means[:-1]).mean())


def information_coefficient(factor, prices, period=1, quantiles=5):
    import alphalens as al

    stacked = factor.stack()
    stacked.index.names = ["date", "asset"]
    data = al.utils.get_clean_factor_and_forward_returns(
        stacked, prices, periods=(period,), quantiles=quantiles, max_loss=0.5)
    return al.performance.factor_information_coefficient(data).iloc[:, 0]
```

The French library dates monthly returns by month, as periods. `to_timestamp(how="end")` turns each month into its last day, which matches the month-end dates `factors.to_monthly` produces in Session 3. Converting at the boundary, once, is the same habit as in Session 3.

`monotonic_share` asks a question that only the ends of a sort cannot answer. If a characteristic truly drives returns, the average return should rise through all five quintiles, not only from the bottom one to the top one. The function returns the share of the four adjacent pairs that rise.

To test the module, run:

```bash
pytest tests/test_factor_research.py
```

## Sort the market on profitability

To load the five value-weighted quintiles and summarize them, run Step 1. The output is similar to the following:

```
       mean (annual)  volatility  Sharpe
Lo 20         0.0985      0.2017  0.3896
Qnt 2         0.1274      0.1736  0.6169
Qnt 3         0.1350      0.1642  0.6980
Qnt 4         0.1500      0.1598  0.8146
Hi 20         0.1492      0.1536  0.8397
Months: 132  adjacent pairs that rise: 0.75
```

Over 132 months, the least profitable fifth of US stocks averaged 9.85% a year and the most profitable 14.92%. Volatility fell as profitability rose, so the Sharpe ratio rose from 0.39 to 0.84. Three of the four adjacent pairs rise; the top two quintiles are about equal.

## Ask what explains the factor

The long-short factor buys the top quintile and sells the bottom one. To regress it on three models, run Step 2. The output is similar to the following:

```
High minus low profitability, CAPM  (R-squared 0.058)
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0532  1.6046 -0.0118   0.1181
mkt_rf           -0.1896 -2.8829 -0.3185  -0.0607

High minus low profitability, FF3  (R-squared 0.319)
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0211  0.7373 -0.0350   0.0772
mkt_rf           -0.0427 -0.7023 -0.1618   0.0764
smb              -0.6935 -7.2122 -0.8820  -0.5050
hml               0.1816  2.7140  0.0504   0.3127

High minus low profitability, FF5  (R-squared 0.790)
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0038  0.2111 -0.0317   0.0393
mkt_rf           -0.0900 -2.3556 -0.1649  -0.0151
smb              -0.2541 -4.4393 -0.3663  -0.1419
hml              -0.1820 -2.9162 -0.3043  -0.0597
rmw               1.1998 18.2924  1.0712   1.3283
cma               0.3504  3.1210  0.1303   0.5704
```

The alpha shrinks as each model adds factors, the pattern Session 3 described:

- Against the market alone, the spread earned 5.32% a year, with a t-statistic of 1.60.
- Adding size and value cut it to 2.11%. Much of the spread was a bet on large companies over small ones: the SMB loading is −0.69.
- In the five-factor model, alpha is 0.38% a year with a t-statistic of 0.21. RMW, the profitability factor, has a loading of 1.20 and explains most of the rest.

The last result is close to circular, and that is the point. RMW is a profitability spread, built from the same kind of sort. Once a factor is in the model, a strategy built on it has no alpha left. Whether its premium is worth holding is then a question about the premium, not about skill.

## Compare Candidate A with the account

To compare the top quintile with SPY, run Step 3. The output is similar to the following:

```
              CAGR  volatility  Sharpe  max drawdown
Candidate A 0.1465      0.1536  0.8397       -0.2367
SPY         0.1342      0.1495  0.7867       -0.2393
Correlation with SPY: 0.973

Candidate A, CAPM
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0155  1.2816 -0.0082   0.0392
mkt_rf            0.9594 39.1684  0.9114   1.0074

Candidate A, FF5
                estimate  t_stat  ci_low  ci_high
alpha (annual)    0.0023  0.2796 -0.0139   0.0185
mkt_rf            0.9881 63.8112  0.9578   1.0185
smb              -0.0567 -1.9224 -0.1145   0.0011
hml              -0.1866 -6.1234 -0.2463  -0.1268
rmw               0.2537  8.3813  0.1943   0.3130
cma               0.1248  2.7377  0.0355   0.2142
```

Candidate A compounded at 14.65% a year against SPY's 13.42%, with similar volatility and drawdown. Its correlation with SPY is 0.973: it is almost the same portfolio. Against the market alone, its alpha is 1.55% a year with a t-statistic of 1.28, which is not distinguishable from zero. Against five factors it is 0.23%. Its extra return is a modest tilt toward profitability (RMW 0.25) and away from value (HML −0.19).

The monthly returns in this comparison are from a month-end sort. They are not net of the trading needed to rebuild the portfolio each June. Session 11 adds those costs, and Session 13 decides whether Candidate A enters the portfolio.

## The information coefficient, on a planted answer

Sorted portfolios answer whether a rule worked. The **information coefficient** (IC) answers how well a signal ranks assets, one day at a time: it is the rank correlation between the signal today and the return that follows. Small values matter: a modest IC, applied across many assets and many days, can add up to a meaningful edge.

alphalens-reloaded computes it, but you should not trust its number until you have seen it recover a known one. Step 4 builds 60 assets over 400 days whose next-day return is 0.001 times today's signal plus noise with a standard deviation of 0.01. The true correlation is 0.1. For normal data, a rank correlation of 0.1 corresponds to about 0.095. Run Step 4. The output is similar to the following:

```
mean daily IC      0.0846
standard error     0.0062
days             399.0000
```

The estimate is 0.085, with a standard error of 0.006. That is within about 2 standard errors of 0.095, the value it should recover. The test `test_alphalens_recovers_a_planted_ic` makes the same check with a tolerance.

The IC needs a signal value for every asset on every day. Applying it to profitability needs point-in-time accounting data for thousands of companies, which Session 10 discusses. Until then, the French portfolios are the honest test.

## Exercises

1. Load the equal-weighted quintiles with `weighting="equal"`. Is the profitability spread larger or smaller, and what does that say about small companies?
2. Repeat Steps 1 and 2 for the investment sort. Does the low-investment quintile earn more, as the CMA factor suggests?
3. Split the 132 months into 2015 to 2019 and 2020 to 2025. Does Candidate A's CAPM alpha have the same sign in both halves?
4. In Step 4, halve the signal's effect to 0.0005. How many days of data does alphalens need before the IC's 95% interval excludes zero?

## Commit your work

```bash
git add edgelab tests notebooks
git commit -m "Session 7: sorted portfolios, factor regressions and Candidate A"
```

## Check your understanding

1. Why test Candidate A on the French library's portfolios instead of stocks from yfinance?

    <details><summary>Answer</summary>

    yfinance has neither delisted companies nor the dates when accounts became public. The French portfolios are built from CRSP, which includes delisted stocks, using accounts that had been public for months.

    </details>

1. The profitability spread has a CAPM alpha of 5.32% and a five-factor alpha of 0.38%. Which is right?

    <details><summary>Answer</summary>

    Both, relative to their models. Alpha is defined by the factors in the model, and the five-factor model includes RMW, a factor built from the same idea.

    </details>

1. What does a mean daily information coefficient of 0.085 measure?

    <details><summary>Answer</summary>

    The average rank correlation between a signal and the next day's returns across assets. It is modest for one day, and can add up across many assets and days.

    </details>

## Summary

- Testing a selection rule needs every company, the accounts as known at the time, and many companies. The French library's sorted portfolios meet all three.
- From 2015 to 2025, the most profitable fifth of US stocks averaged 14.92% a year and the least profitable 9.85%.
- The long-short profitability spread had no alpha against the five-factor model: 0.38% a year, with RMW explaining most of it.
- Candidate A beat SPY by 1.23 points a year with a 0.973 correlation. Its CAPM alpha of 1.55% had a t-statistic of 1.28. Session 13 decides it.
- alphalens recovered a planted information coefficient within its standard error.

## Next session

In Session 8, you test technical signals the same way: as features with a hypothesis, a known-answer test and a result. You build Candidates B and C, a trend sleeve across five ETFs and a weekly reversal across nine sector ETFs.
