# Session 15: Rates, discounting and the cash sleeve

## Module IV: from forecast to portfolio

Module IV combines what survived Module III into a portfolio. That portfolio is sized for evidence that may be wrong, and its risk is measured before any money moves. By the end of the module, Sessions 15 to 20, you can:

- build a Treasury yield curve, compute duration, and run the account's cash sleeve;
- turn a forecast into a position with volatility targeting and buffering;
- compute value at risk and expected shortfall, and backtest them with the Kupiec test;
- forecast volatility with EWMA and GARCH, estimate covariance robustly, and attribute risk to factors;
- build portfolios by mean–variance, Black–Litterman, risk parity and hierarchical risk parity, and compare their risk contributions;
- size exposure with fractional Kelly under estimation error, within margin rules.

The module closes at the end of Session 20 with a checkpoint: the draft decision memo, written for feedback.

In this session, you start with the asset every portfolio holds and every Sharpe ratio subtracts: cash. You load the US Treasury yield curve from FRED, price bonds from their yields, and measure how much a bond's price moves when its yield moves. You check your bond formulas against QuantLib. You build discount factors from the curve, and compare them with the flat rate Session 6 assumed. Then you turn the 3-month Treasury bill rate into the daily return of a cash sleeve, and check it against the risk-free rate every earlier session used.

Module III shortlisted Candidate B, whose returns are measured over cash. Before you can size it against SPY, you need to know what cash itself earned.

The question for the account: *what does holding cash earn, and does the risk-free rate the workshop has used measure it correctly?*

## Objectives

- Load Treasury yields from FRED with pandas-datareader, inside the seal from Session 13.
- Price a bond from its yield, and compute its modified duration and convexity.
- Check your bond formulas against QuantLib.
- Predict a bond's price change from its duration and convexity, and test the prediction on TLT in 2022.
- Bootstrap discount factors and zero rates from one day's par yields.
- Turn a Treasury bill's discount yield into the daily return of a cash sleeve, and compare it with the French risk-free rate.
- Measure what cash earned for the account and for Candidate B.

## Before you begin

- Complete Session 14.
- Allow about 2.5 hours.
- You create `edgelab/rates.py`.
- The notebook is `notebooks/s15_rates.py`. It downloads Treasury yields from FRED, which needs no account through pandas-datareader.
- QuantLib was installed with the other libraries. If your project predates Module IV, run `pip install -e ".[dev]" -c constraints.txt` again.

## Two ways to quote a yield

A bond pays a coupon c a year, in two halves, and returns its face value of 100 at maturity. Its **yield to maturity** y is the one discount rate that makes the present value of those payments equal to its price:

P = Σ (100 × c/2) / (1 + y/2)^k + 100 / (1 + y/2)^n

The sum runs over the n half-year periods to maturity. Compounding twice a year makes y a **bond-equivalent yield**. FRED's constant-maturity series, such as DGS10 for 10 years, are quoted that way. They are **par yields**: the coupon rate at which a new bond of that maturity would sell for exactly 100.

Treasury bills are quoted differently. A bill pays no coupon. It sells at a discount to its face value. Its **discount yield** d sets its price for a bill with t days to maturity:

P = 100 × (1 − d × t / 360)

The discount is taken from the face value, not from the price you pay, and over a 360-day year. So a bill quoted at 5% earns more than 5% on the money invested. FRED's DTB3, the 3-month bill rate, is a discount yield.

Mixing the two conventions is a quiet source of error. Your code converts each one where it enters.

## Write the rates module

Create `edgelab/rates.py` and start it with the loaders. Every loader in the workshop respects the seal from Session 13, so this one checks it before it downloads:

```python
import numpy as np
import pandas as pd

from . import END, START
from .data import cache_dir, require_unsealed

CURVE = {"DGS1MO": 1 / 12, "DGS3MO": 0.25, "DGS6MO": 0.5, "DGS1": 1.0, "DGS2": 2.0,
         "DGS3": 3.0, "DGS5": 5.0, "DGS7": 7.0, "DGS10": 10.0, "DGS20": 20.0, "DGS30": 30.0}


def load_fred(series, start=START, end=END, refresh=False):
    require_unsealed(end)
    series = list(series)
    path = cache_dir() / f"fred_{'_'.join(series)}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)
    import pandas_datareader.data as web

    raw = web.DataReader(series, "fred", start, end) / 100.0
    raw.index = pd.DatetimeIndex(raw.index, name="date")
    out = raw.dropna(how="all")
    out.to_csv(path)
    return out


def treasury_curve(start=START, end=END, refresh=False):
    return load_fred(CURVE, start, end, refresh).rename(columns=CURVE)
```

FRED reports yields in percent and leaves holidays as blanks. `load_fred` converts to decimals and drops a day only when every series is blank. `treasury_curve` renames each series to its maturity in years.

Add the bond formulas to `edgelab/rates.py`. Each one works from the same list of cash flows:

```python
def cash_flows(coupon, years, freq=2, face=100.0):
    n = int(round(years * freq))
    times = np.arange(1, n + 1) / freq
    amounts = np.full(n, face * coupon / freq)
    amounts[-1] += face
    return times, amounts


def bond_price(coupon, years, ytm, freq=2, face=100.0):
    times, amounts = cash_flows(coupon, years, freq, face)
    return float(np.sum(amounts / (1 + ytm / freq) ** (times * freq)))


def modified_duration(coupon, years, ytm, freq=2):
    times, amounts = cash_flows(coupon, years, freq)
    pv = amounts / (1 + ytm / freq) ** (times * freq)
    macaulay = np.sum(times * pv) / np.sum(pv)
    return float(macaulay / (1 + ytm / freq))


def convexity(coupon, years, ytm, freq=2):
    times, amounts = cash_flows(coupon, years, freq)
    pv = amounts / (1 + ytm / freq) ** (times * freq)
    return float(np.sum(pv * times * (times + 1 / freq)) / (np.sum(pv) * (1 + ytm / freq) ** 2))
```

The **Macaulay duration** is the average time to the bond's payments, each weighted by its share of the price. The **modified duration** D divides it by 1 + y/2. It is −(1/P) dP/dy: the percentage fall in price for each unit rise in yield. **Convexity** C is (1/P) d²P/dy²: how fast the duration itself changes. Together they give a second-order Taylor expansion of the price:

ΔP / P ≈ −D × Δy + ½ × C × Δy²

These formulas assume the bond is priced on a coupon date, so no interest has accrued. That is all this workshop needs.

Read two tests in `tests/test_rates.py`. `test_price_is_the_discounted_cash_flows` prices a 3-year 6% bond at an 8% yield by hand, as six discounted payments, and compares. `test_duration_and_convexity_predict_a_small_move` moves a 20-year bond's yield by 1 and 10 basis points. It requires duration alone to predict the price change within 5%, and duration with convexity within 0.1%.

## The curve, 2015 to 2025

Run Step 1 of the notebook. It loads the curve and shows four maturities at the end of each year. The output is similar to the following:

```
Days: 2750  maturities (years): [0.08, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 20.0, 30.0]
      3 months  2 years  10 years  30 years
2015    0.0016   0.0106    0.0227    0.0301
2016    0.0051   0.0120    0.0245    0.0306
2017    0.0139   0.0189    0.0240    0.0274
2018    0.0245   0.0248    0.0269    0.0302
2019    0.0155   0.0158    0.0192    0.0239
2020    0.0009   0.0013    0.0093    0.0165
2021    0.0006   0.0073    0.0152    0.0190
2022    0.0442   0.0441    0.0388    0.0397
2023    0.0540   0.0423    0.0388    0.0403
2024    0.0437   0.0425    0.0458    0.0478
2025    0.0367   0.0347    0.0418    0.0484

10-year minus 3-month below zero on 738 days, from 2019-03-22 to 2025-10-16
Deepest inversion: -0.0189 on 2023-05-04
```

The decade held three different worlds for cash. At the end of each year from 2015 to 2021, the 3-month yield stood between 0.06% and 2.45%, and near zero at the ends of 2020 and 2021. In 2022 the Federal Reserve raised rates quickly, and the 3-month yield reached 4.42% by the end of the year. By the end of 2023 it was 5.40%.

When short rates sit above long ones, the curve is **inverted**. The 10-year yield sat below the 3-month yield on 738 days between March 22, 2019, and October 16, 2025. The gap was deepest on May 4, 2023, at 1.89 percentage points.

## Check the formulas against QuantLib

QuantLib is the standard open-source library for pricing fixed income and derivatives. Its interface is large, which is why this session writes the formulas first and uses QuantLib to check them. The two disagree only if one of them is wrong.

Run Step 2. It builds a 10-year 4% bond in QuantLib, priced at a 5% yield with a 30/360 day count, and compares it with your functions. The output is the following:

```
A 10-year 4% bond at a 5% yield
                        edgelab      QuantLib
price             92.2054188572 92.2054188572
modified duration  8.0542310612  8.0542310612
convexity         77.1116752912 77.1116752912
```

The two agree to ten decimal places. `test_matches_quantlib` makes that agreement a permanent test.

## Duration and TLT's 2022

TLT, one of Candidate B's five ETFs, holds Treasury bonds with more than 20 years to maturity. In 2022, long yields rose more than in any year of the window. Duration should predict most of what that did to TLT.

Before you run the next step, write two numbers in your journal. First, the loss duration alone predicts for a bond with a modified duration of about 20, when its yield rises 2.14 percentage points. Second, whether the true loss is larger or smaller than that, and why.

Run Step 3. It uses the average of the 20-year and 30-year yields as TLT's yield, and a 25-year bond, about the middle of TLT's holdings, as its stand-in. The output is similar to the following:

```
Long yield: 0.0192 at the end of 2021, 0.0406 at the end of 2022, a rise of 0.0214
A 25-year par bond: modified duration 19.78, convexity 460.8
duration alone           -0.4223
duration and convexity   -0.3173
exact repricing          -0.3335
TLT's price, 2022        -0.3282
Name: price change, dtype: float64
```

Duration alone predicts a loss of 42.23%. That overstates it by 9 points. The price of a bond is a convex function of its yield: as the yield rises, the duration falls, so each further rise costs less. The convexity term adds back ½ × 460.8 × 0.0214², or 10.50 points. With it, the prediction is −31.73%, against an exact repricing of −33.35%.

TLT's price fell 32.82% in 2022. A single stand-in bond, with no change in the fund's holdings over the year, came within about half a point. For a move this large, the third-order terms still matter: they account for the 1.62 points between the Taylor expansion and the exact price.

The lesson for Candidate B is about TLT's risk. A fund that is "just Treasuries" lost a third of its price in one year. Its risk is duration, not default, and duration is a large exposure.

## Discount factors from the curve

A par yield is a blend of rates for different horizons. To discount one cash flow at one date, you want the **discount factor** D(t), the price today of $1 paid at time t, or the **zero rate** z(t) it implies: D(t) = e^(−z(t) × t).

You can extract discount factors from par yields one maturity at a time, a method called **bootstrapping**. A par bond sells for 100, so with semiannual coupons c = y/2:

1 = c × [D(0.5) + D(1) + … + D(t)] + D(t)

At the first coupon date this has one unknown. At each later date, every earlier factor is already known, so the equation solves for the new one:

D(t) = (1 − c × [D(0.5) + … + D(t − 0.5)]) / (1 + c)

Add the bootstrap to `edgelab/rates.py`. It interpolates the par yields linearly onto every half-year, then solves for each factor in turn:

```python
def bootstrap_discount_factors(par_yields, freq=2):
    curve = par_yields.dropna().sort_index()
    grid = np.arange(1, int(round(curve.index[-1] * freq)) + 1) / freq
    par = np.interp(grid, curve.index.to_numpy(float), curve.to_numpy(float))
    factors = np.empty(len(grid))
    for n, y in enumerate(par):
        c = y / freq
        factors[n] = (1 - c * factors[:n].sum()) / (1 + c)
    return pd.Series(factors, index=pd.Index(grid, name="years"), name="discount factor")


def zero_rates(discount_factors):
    t = discount_factors.index.to_numpy(float)
    return pd.Series(-np.log(discount_factors.to_numpy()) / t, index=discount_factors.index,
                     name="zero rate")
```

`test_bootstrap_recovers_a_known_curve` starts from a known zero curve and computes the par yield it implies at every maturity. It then bootstraps those par yields, and requires the original discount factors back to 12 decimal places. `test_par_bond_prices_at_par_on_the_curve` prices a 10-year par bond with the bootstrapped factors and requires exactly 100.

Run Step 4. It bootstraps three days: the end of 2021, the deepest inversion, and February 19, 2025, the day Session 6 valued Lilly. The last row prices $1 a year for 10 years with each day's factors, and with the flat 4.5% Session 6 assumed. The output is similar to the following:

```
                        2021-12-31  2023-05-04  2025-02-19  flat 4.5%
zero, 6 months              0.0019      0.0498      0.0429        NaN
zero, 2 years               0.0073      0.0370      0.0424        NaN
zero, 10 years              0.0153      0.0334      0.0450        NaN
zero, 30 years              0.0192      0.0373      0.0475        NaN
$1 a year for 10 years      9.2936      8.3557      7.9144     7.9127

10-year par yield on 2025-02-19: 0.0453
```

The zero rates are continuously compounded. On February 19, 2025, the curve was nearly flat: the zero rates shown run from 4.24% to 4.75%. Ten years of $1 payments were worth $7.9144 on the curve and $7.9127 at a flat 4.5%: a difference of 0.02%. The 10-year par yield that day was 4.53%. Session 6's assumption was a fair simplification on that date.

It would not have been on the other two. At the end of 2021, the same payments were worth $9.29, 17% more than at 4.5%. During the inversion, a 6-month dollar was discounted at 4.98% and a 10-year dollar at 3.34%. A single rate cannot describe either curve. When you value a cash flow on a date, use the curve's rate for that cash flow's horizon.

## The cash sleeve

Cash in this workshop means a sleeve that holds 3-month Treasury bills and rolls them as they mature. To compute its daily return, first convert the discount yield to the bill's own compound return. A bill bought at P = 100 × (1 − d × 91/360) and repaid at 100 grows by 100/P in 91 days, which is (100/P)^(365/91) − 1 a year. Each day then earns that rate over the calendar days since the previous quote, so a weekend earns three days of interest.

Add the cash sleeve to `edgelab/rates.py`. Two helpers follow it. `interest_on_cash` computes the interest a cash balance would earn, and `on_days` compounds daily returns onto other dates, such as trading days. The last function loads the French library's monthly risk-free rate, to compare with the daily one:

```python
def bill_price(discount_yield, days=91, face=100.0):
    return face * (1 - discount_yield * days / 360)


def tbill_returns(discount_yield, days=91):
    d = discount_yield.dropna()
    annual = (100.0 / bill_price(d, days)) ** (365 / days) - 1
    elapsed = d.index.to_series().diff().dt.days
    # Each day earns the yield quoted on the previous day.
    out = (1 + annual.shift(1)) ** (elapsed / 365) - 1
    return out.dropna().rename("T-bill sleeve")


def interest_on_cash(cash, rate):
    rate = rate.reindex(cash.index).fillna(0.0)
    return float((cash.shift(1) * rate).sum())


def on_days(returns, index):
    growth = (1 + returns).cumprod()
    return growth.reindex(index, method="ffill").pct_change().dropna()


def french_monthly_rf(start=START, end=END, refresh=False):
    require_unsealed(end)
    path = cache_dir() / f"ff_monthly_rf_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)["rf"]
    import pandas_datareader.data as web

    rf = web.DataReader("F-F_Research_Data_Factors", "famafrench", start=start, end=end)[0]["RF"] / 100.0
    rf.index = pd.DatetimeIndex(rf.index.to_timestamp(how="end").normalize(), name="date")
    rf = rf.rename("rf")
    rf.to_csv(path)
    return rf
```

`test_bill_returns_use_only_the_previous_quote` changes the last day's quote to 20% and requires every return to stay the same. The rate quoted at a day's close cannot have earned interest on that day.

Run Step 5. It compounds each source by calendar year: the T-bill sleeve, the French monthly risk-free rate, and the French daily rate that earlier sessions used, directly or compounded to months. The output is similar to the following:

```
      T-bill sleeve  French, monthly  French, daily
date                                               
2015         0.0005           0.0001         0.0000
2016         0.0032           0.0021         0.0000
2017         0.0094           0.0079         0.0000
2018         0.0199           0.0180         0.0254
2019         0.0212           0.0214         0.0255
2020         0.0037           0.0045         0.0062
2021         0.0005           0.0001         0.0000
2022         0.0205           0.0141         0.0129
2023         0.0528           0.0494         0.0513
2024         0.0525           0.0525         0.0517
2025         0.0423           0.0425         0.0513

Compounded, 2015 to 2025:
T-bill sleeve     0.2489
French, monthly   0.2322
French, daily     0.2457
dtype: float64

French daily rf, values in percent a day: {0.0: 1342, 0.01: 651, 0.02: 773}
```

The T-bill sleeve and the French monthly rate agree closely, year by year. The French monthly rate is the return on a 1-month bill, and the sleeve holds 3-month bills. Three-month bills usually yield a little more, most visibly in 2022, when the market expected the rate rises still to come. Over the 11 years, the sleeve compounded to 24.89% and the monthly rate to 23.22%.

The daily column is the surprise. The French daily risk-free rate takes only three values: 0, 0.01% and 0.02% a day. It is rounded to hundredths of a percent, and 0.01% a day is about 2.5% a year. So 2017 shows no interest at all, though bills paid 0.94%. And 2025 shows 5.13%, though bills paid 4.23%. Over the whole window the rounding errors offset each other, and the daily series compounds to 24.57%.

You did not find this by reading the documentation. You found it by computing the same quantity from a second source, the same habit as every known-answer test.

## What cash means for the account

Run Step 6. It measures the interest the SPY account's idle cash could have earned, and SPY's Sharpe ratio with each risk-free rate. It also splits Candidate B's return into the part its signal earned and the part the bills holding its capital earned. The output is similar to the following:

```
Idle cash in the SPY account: mean $176.32, at most $525.59
Interest it would have earned in T-bills: $47.75
SPY's Sharpe ratio, French daily rf: 0.6866   T-bill sleeve: 0.6853

Candidate B, 2016-02-29 to 2025-12-31:
over cash, a year                     0.0078
T-bills, a year                       0.0224
with its capital in T-bills, a year   0.0301
growth over cash                      0.0670
growth in T-bills                     0.2480
growth with its capital in T-bills    0.3313
dtype: float64
```

The ledger has assumed that cash earns nothing. For the SPY account that cost $47.75 in 11 years. The account kept $176 idle on average, the leftover from buying whole shares. The assumption was harmless here. It would not be for an account that holds 30% in cash.

SPY's Sharpe ratio is 0.6866 with the French daily rate and 0.6853 with the T-bill sleeve. Over 11 years the daily rate's rounding averages out. Over one year it does not, so this workshop uses the T-bill sleeve or the French monthly rate for any window shorter than a few years.

Candidate B shows why the cash sleeve matters to Module IV. A long–short sleeve needs little capital to trade, and the rest sits in bills. From February 2016 to December 2025, B's sleeve grew 33.13% with its capital in bills. The bills earned 24.80% of that by themselves, and the trend signal added 6.70%. Every Sharpe ratio in this workshop subtracts cash for that reason. An investor who compares the 33% with SPY credits the signal with what any holder of cash earned.

## Exercises

1. Rerun Step 3 with a 20-year bond and with a 30-year bond as TLT's stand-in. Which comes closest to TLT's 2022 price change? What does that suggest about TLT's duration?
2. Rerun Session 6's cost of equity with the 10-year par yield on February 19, 2025, instead of the assumed 4.5%. How much does the growth the price required change?
3. Convert DTB3 to a bond-equivalent yield with 365 × d / (360 − d × 91), and compare it with DGS3MO on the same days. How large is the average gap, and which way does it go?
4. Bootstrap the curve on the last trading day of each year. On how many of the 11 year-ends was the 10-year zero rate below the 6-month zero rate?
5. Compute SPY's Sharpe ratio for each calendar year, once with the French daily rate and once with the T-bill sleeve. In which year do the two differ most, and by how much?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 15: the Treasury curve, duration, discount factors and the cash sleeve"
```

## Check your understanding

1. Why does duration alone overstate TLT's loss in 2022?

    <details><summary>Answer</summary>

    A bond's price is a convex function of its yield. As the yield rises, the duration falls, so each further rise costs less than the one before. Duration assumes a straight line. The convexity term adds back ½ × C × Δy², which was 10.50 points for a 2.14-point rise.

    </details>

1. Why does a bill quoted at a 5% discount yield earn more than 5% a year?

    <details><summary>Answer</summary>

    The discount is computed on the face value, not on the lower price you pay, and over a 360-day year instead of 365. Measured on the money you invest, over a calendar year, the return is higher: about 5.2% for a 91-day bill.

    </details>

1. Candidate B's sleeve grew 33.13% from 2016 to 2025, but only 6.70% over cash. Which number measures the trend signal, and why?

    <details><summary>Answer</summary>

    The 6.70%. The other 24.80% is what the bills holding B's capital earned, which any holder of cash earned without the signal.

    </details>

## Summary

- At the year-ends from 2015 to 2025, the 3-month yield stood between 0.06% and 5.40%. The 10-year yield sat below the 3-month yield on 738 days, most deeply by 1.89 points on May 4, 2023.
- Your bond price, duration and convexity agree with QuantLib to ten decimal places.
- In 2022, long yields rose 2.14 points. Duration alone predicted a 42.23% loss for a 25-year bond, and duration with convexity 31.73%. TLT's price fell 32.82%.
- On February 19, 2025, the curve was nearly flat, and Session 6's flat 4.5% valued ten years of payments within 0.02% of the curve.
- The T-bill sleeve compounded to 24.89% over 11 years, against 23.22% for the French monthly rate. The French daily rate is rounded to 0.01% a day, so single years differ from the T-bill sleeve by up to 0.94 points.
- Of Candidate B's 33.13% growth with its capital in bills, the bills earned 24.80% and the signal 6.70%.

## Next session

In Session 16, you turn a forecast into a position. You size SPY to a target volatility with an EWMA estimate, and add a buffer that stops small trades. Then you compare Candidate B's long-or-short rule with a continuous position, scaled the way Robert Carver scales forecasts.
