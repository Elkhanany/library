# Session 6: Discounting and the expectations in a price

In this session, you value Eli Lilly on February 19, 2025, the day its fiscal 2024 10-K became public. You use only what was known that day: the filing's cash flows, the closing price and a discount rate estimated from returns before that date. Then you run the valuation backward. Instead of asking what Lilly is worth, you ask how fast its free cash flow had to grow to justify the price. Last, you measure how fast the price absorbed news, with an event study of Lilly's 46 earnings releases from 2016 to 2025.

The question for the account: *what did the market expect from Lilly, and how sure could anyone be of it?*

## Objectives

- Write present-value, Gordon growth and two-stage discounted cash flow functions.
- Test the two-stage model against the Gordon formula, its known answer.
- Estimate a discount rate with the capital asset pricing model, from data available on the valuation date.
- Solve for the growth a market price implies, and measure how sensitive that answer is.
- Date each earnings release to the first session that could react to it, and measure the price's reaction with a market-model event study.

## Before you begin

- Complete Session 5.
- Allow about 2.5 hours.
- You create `edgelab/valuation.py` and `edgelab/events.py`.
- The notebook is `notebooks/s06_valuation.py`.

## A value is a present value

A dollar received in t years is worth 1/(1 + r)^t dollars today, where r is the discount rate: the return investors require for bearing the risk of that dollar. The value of a business to its shareholders is the present value of the cash it hands them in the future:

V = Σ CF_t / (1 + r)^t

If cash flow starts at CF₁ next year and grows at a constant rate g forever, the sum has a closed form, the **Gordon growth model**:

V = CF₁ / (r − g), for r > g

Nobody believes a company grows at one rate forever, so practitioners use stages. A **two-stage model** grows the most recent cash flow CF₀ at a high rate g₁ for N years, then at a lower terminal rate g₂ forever. The terminal value at year N is a Gordon value, discounted back N years:

V = Σ_(t=1..N) CF₀(1 + g₁)^t / (1 + r)^t + [CF₀(1 + g₁)^N (1 + g₂) / (r − g₂)] / (1 + r)^N

**Run backward**, the same formula answers a better question. Fix V at the market value and solve for g₁: the first-stage growth rate the price requires. That is a reverse discounted cash flow (DCF). It turns a price into a claim about the future that you can judge.

## Write the valuation module

Create `edgelab/valuation.py`:

```python
import numpy as np
from scipy.optimize import brentq


def cost_of_equity(rf, beta, erp):
    return rf + beta * erp


def present_value(cash_flows, rate):
    cf = np.asarray(cash_flows, dtype=float)
    years = np.arange(1, len(cf) + 1)
    return float(np.sum(cf / (1 + rate) ** years))


def gordon_value(next_cash_flow, rate, growth):
    if rate <= growth:
        raise ValueError("The discount rate must exceed the growth rate.")
    return next_cash_flow / (rate - growth)


def two_stage_value(cf0, growth, years, terminal_growth, rate):
    flows = cf0 * (1 + growth) ** np.arange(1, years + 1)
    terminal = gordon_value(flows[-1] * (1 + terminal_growth), rate, terminal_growth)
    return present_value(flows, rate) + terminal / (1 + rate) ** years


def implied_growth(value, cf0, years, terminal_growth, rate):
    def gap(g):
        return two_stage_value(cf0, g, years, terminal_growth, rate) - value

    return float(brentq(gap, -0.5, 2.0))


def terminal_share(cf0, growth, years, terminal_growth, rate):
    total = two_stage_value(cf0, growth, years, terminal_growth, rate)
    flows = cf0 * (1 + growth) ** np.arange(1, years + 1)
    return 1 - present_value(flows, rate) / total
```

`implied_growth` uses SciPy's `brentq`, a root finder. It searches between −50% and +200% a year for the growth rate at which the model's value equals the market's. When CF₀ is positive, the model's value rises with g₁, so there is at most one answer in that range. When CF₀ is negative, faster growth only makes the value more negative, and no growth rate justifies a positive price.

To test the module, run:

```bash
pytest tests/test_valuation.py
```

Read `test_two_stage_with_equal_growth_is_gordon`. When the first-stage and terminal growth rates are equal, the two-stage model is one constant-growth stream, so its value must equal the Gordon formula exactly. The test also checks a 20-year annuity against its closed form, and checks that solving for growth and then valuing at that growth returns the starting value.

## What was known on the filing date

To collect the inputs, run Step 1:

```python
filed, fin = FU.annual_report("LLY", 2024)
income, cash = FU.statement(fin, "income"), FU.statement(fin, "cash_flow")
P = "2024-12-31"
operating = FU.line(cash, "NetCashProvidedByUsedInOperatingActivities", P)
fcf0 = operating + FU.line(cash, "CapitalExpenses", P)
shares = FU.line(income, "SharesFullyDilutedAverage", P)
lly = data.load_prices("LLY")
price = lly["close"].asof(filed)
market_cap = price * shares
```

The output is similar to the following:

```
filing date                         2025-02-19
price                                 867.0500
diluted shares (millions)             904.0590
market value ($ billions)             783.8643
free cash flow ($ billions)             3.7601
operating cash flow ($ billions)        8.8179
free cash flow yield                    0.0048
```

At the close on the filing date, Lilly's shares were worth $783.86 billion. Its free cash flow for 2024 was $3.76 billion: a free cash flow yield of 0.48%. A Treasury bond paid about ten times that.

The share count is the diluted weighted average from the income statement, 904 million. The 10-K's cover reports 948 million shares outstanding. Of those, 50 million sit in an employee benefit trust, and Lilly excludes them from its per-share figures. Data services that use the cover count show a market value near $820 billion. Either choice is defensible. Use one consistently.

The headline numbers were public 13 days earlier, in the earnings release of February 6. Valuing on the 10-K's filing date is the conservative choice. The event study at the end of this session measures how the price reacted to the releases themselves.

## A discount rate from the same date

The capital asset pricing model gives a discount rate for equity: r = rf + β × ERP. You need three inputs:

- **β**, Lilly's market beta. Session 3 estimated it on 2015 to 2025, but on February 19, 2025, the returns after that date did not exist yet. Step 2 regresses only the returns before the filing date.
- **rf**, the risk-free rate. A long-term Treasury yield is the usual choice for discounting long-lived cash flows. The notebook assumes 4.5%, close to the 10-year Treasury yield in February 2025. Check it against FRED's DGS10 series if you have access.
- **ERP**, the equity risk premium: the extra return investors require for holding stocks instead of Treasury bonds. The notebook assumes 5%. Estimates differ widely, so Step 4 shows how much the choice matters.

Run Step 2. The output is similar to the following:

```
beta, 2015 to the filing date   0.6434
risk-free rate (assumed)        0.0450
equity risk premium (assumed)   0.0500
cost of equity                  0.0772
```

The cost of equity is 7.72%. Two of its three inputs are assumptions you typed in. Treat the number as one point in a range, not a fact.

## The growth the price requires

Assume 10 years of high growth, then 3% a year forever, roughly nominal economic growth. Before you run Step 3, write in your journal the growth rate you think the price requires.

To solve for the first-stage growth from three different starting cash flows, run Step 3. The output is similar to the following:

```
from free cash flow                          0.3238
from operating cash flow less depreciation   0.2381
from operating cash flow                     0.2086
Share of value after year 10: 0.823
```

To justify $783.86 billion at a 7.72% discount rate, Lilly's free cash flow had to grow 32.4% a year for ten years. That turns $3.76 billion into about $62 billion by 2034. Even then, 82.3% of the value comes after year 10, from the terminal assumption alone.

The answer depends on which cash flow you start from. Lilly's 2024 capital expenditure, $5.06 billion, was unusually large because it was building factories. Three bases bracket the judgment:

- **Free cash flow**, $3.76 billion, treats 2024's building program as permanent: 32.4% a year.
- **Operating cash flow less depreciation**, $7.05 billion, assumes capital spending falls back to roughly what maintaining the equipment requires: 23.8% a year.
- **Operating cash flow**, $8.82 billion, assumes Lilly never spends on equipment again, which no one believes: 20.9% a year. It is a lower bound, not an estimate.

Session 5's stricter definition, after purchases of drug candidates and companies, gives a negative free cash flow for 2024. From a negative base, no growth rate justifies the price, which is why analysts value such companies on a normalized cash flow instead. Which base is right is a judgment about the business, and the model cannot make it for you.

## How sensitive is that answer?

A valuation that changes a lot with small changes in its assumptions is telling you how little it knows. To vary the discount rate and the terminal growth, run Step 4. The output is similar to the following:

```
         g2 = 2%  g2 = 3%  g2 = 4%
r = 7%    0.3228   0.2962   0.2621
r = 8%    0.3560   0.3340   0.3072
r = 9%    0.3863   0.3675   0.3452
r = 10%   0.4143   0.3979   0.3789
```

Across reasonable assumptions, the required growth ranges from 26% to 41% a year for a decade. The conclusion survives every cell in the grid: the price assumed very fast growth in free cash flow. What the grid cannot tell you is whether that growth was likely. That takes judgment about the drugs, the competition and the capacity, the kind of judgment Session 5's statements inform.

History supplies a base rate. Louis Chan, Jason Karceski and Josef Lakonishok (2003) studied how long US companies sustained fast growth. They report that very few kept it up for a decade. The number that grew faster than the median year after year was close to what chance alone would produce. A price that requires a decade of 24% to 32% growth is betting on one of those few.

## What happened next

The fiscal 2025 10-K was filed on February 12, 2026. Nobody valuing Lilly in February 2025 could have read it. Step 5 reads it anyway, labeled as hindsight:

```
fiscal 2025 10-K filed                 2026-02-12
free cash flow 2025 ($ billions)           8.9720
growth over 2024                           1.3861
growth the price required, per year        0.3238
```

Free cash flow rose 139% in one year, to $8.97 billion. One year of 139% growth does not show that ten years of 32% growth are coming. It does show why a reverse DCF is useful: it names the number that has to come true, so you can watch whether it does.

This step also shows the trap that Session 10 is about. If you had run Step 1 with the fiscal 2025 statements and a price from December 2025, the valuation would have used numbers that were not public until February 2026. A backtest that does that has looked ahead.

## How fast a price absorbs news

A price is the market's forecast, and news revises it. An **event study** measures how far a price moved on one kind of news, and how quickly. It compares the stock's return around each event with what the market alone predicts. The difference is the **abnormal return**.

The prediction comes from the market model of Session 3, fitted separately for each event:

r_stock = α + β × r_market + ε

The model is fitted on the trading days from 250 to 30 days before the event. The window ends a month early, so the event cannot leak into the fit. On each day around the event, the abnormal return is the actual return minus α + β × r_market. The sum of abnormal returns over a span of days is the **cumulative abnormal return (CAR)**.

An event study asks two questions. Did the price move on the day of the news? Did it keep moving afterward? A drift after the news would mean the price absorbed it slowly, and a rule could trade the drift. The academic name for it is post-earnings-announcement drift.

### When the market first heard the news

A US company furnishes each earnings release to the SEC on Form 8-K, under Item 2.02, "Results of Operations and Financial Condition". EDGAR records the minute it accepted the filing. That timestamp decides the **event day**: the first trading session whose closing price could reflect the news. A release before a session's close belongs to that session. A release after the close, or on a day the exchange is shut, belongs to the next session.

Create `edgelab/events.py` and start it with the event day and the list of releases. exchange-calendars knows every NYSE session, holiday and early close:

```python
import numpy as np
import pandas as pd

from . import END, START
from .data import cache_dir

NEW_YORK = "America/New_York"


def event_day(timestamp, calendar="XNYS"):
    import exchange_calendars as xcals

    ts = pd.Timestamp(timestamp)
    if ts.tzinfo is None:
        raise ValueError("Give the timestamp a time zone, for example America/New_York.")
    # A fixed first session: the library's default moves with today's date.
    cal = xcals.get_calendar(calendar, start="1990-01-01")
    day = ts.tz_convert(NEW_YORK).tz_localize(None).normalize()
    if cal.is_session(day):
        if ts < cal.session_close(day):
            return day
        return cal.next_session(day)
    return cal.date_to_session(day, direction="next")


def earnings_releases(ticker, start=START, end=END, refresh=False):
    path = cache_dir() / f"{ticker}_8k_item_2.02.csv"
    if path.exists() and not refresh:
        found = pd.read_csv(path)
    else:
        from edgar import Company

        filings = Company(ticker).get_filings(form="8-K").to_pandas()
        hits = filings[filings["items"].str.contains("2.02", regex=False, na=False)]
        found = hits[["acceptanceDateTime", "items"]].rename(
            columns={"acceptanceDateTime": "accepted"})
        found.to_csv(path, index=False)
    accepted = pd.to_datetime(found["accepted"], utc=True).dt.tz_convert(NEW_YORK)
    out = pd.DataFrame({"accepted": accepted, "items": found["items"]})
    out["event_day"] = [event_day(t) for t in out["accepted"]]
    keep = out["event_day"].between(pd.Timestamp(start), pd.Timestamp(end))
    return out[keep].sort_values("event_day").reset_index(drop=True)
```

Read `test_event_day_skips_holidays_and_weekends`. EDGAR accepted one of Lilly's releases at 4:57 PM on Thursday, April 14, 2022, after the close. The next day was Good Friday, and the exchange was shut. The test requires the event day to be Monday, April 18. A calendar of business days would have chosen Friday, a day with no prices.

### Abnormal returns

Add the market model and the summaries to `edgelab/events.py`:

```python
def abnormal_returns(stock, market, days, estimation=(-250, -30), window=(-1, 20)):
    import statsmodels.api as sm

    both = pd.concat({"stock": stock, "market": market}, axis=1).dropna()
    dates = both.index
    events = pd.DatetimeIndex(days)
    offsets = range(window[0], window[1] + 1)
    abnormal, sigma = {}, {}
    for day in events:
        if day not in dates:
            continue
        i = dates.get_loc(day)
        if i + estimation[0] < 0 or i + window[1] >= len(dates):
            continue
        fit_days = both.iloc[i + estimation[0]: i + estimation[1] + 1]
        fit_days = fit_days[~fit_days.index.isin(events)]
        fit = sm.OLS(fit_days["stock"], sm.add_constant(fit_days["market"])).fit()
        around = both.iloc[i + window[0]: i + window[1] + 1]
        predicted = fit.params["const"] + fit.params["market"] * around["market"]
        abnormal[day] = pd.Series((around["stock"] - predicted).to_numpy(), index=offsets)
        sigma[day] = float(np.sqrt(fit.scale))
    return pd.DataFrame(abnormal), pd.Series(sigma, dtype=float)


def cumulative(abnormal, first, last):
    return abnormal.loc[first:last].sum()


def summarize_events(abnormal, spans):
    rows = {}
    for name, (first, last) in spans.items():
        car = cumulative(abnormal, first, last)
        rows[name] = {"mean": car.mean(), "mean absolute": car.abs().mean(),
                      "t-statistic": car.mean() / (car.std(ddof=1) / np.sqrt(len(car))),
                      "events": float(len(car))}
    return pd.DataFrame(rows).T
```

`abnormal_returns` returns a table with one row per event day, from day −1 to day 20, and one column per event. It also returns `sigma`, the residual standard deviation of each event's fit: the size of an ordinary day's surprise. The t-statistic in `summarize_events` divides by the spread of the events' own CARs. That keeps it honest when the news itself makes the stock more volatile, as Brown and Warner (1985) recommend.

The line that drops earlier event days came from a failing test. `test_abnormal_returns_recover_a_planted_jump` plants a 5% jump on 11 event days in simulated returns with a daily noise of 0.8%. Without that line, the fitted noise came out between 0.89% and 0.97%: each estimation window held earlier jumps, and counted them as ordinary days. Lilly reports every quarter, so a year of its returns holds about four earlier releases.

### Lilly's releases and the price's reaction

Run Step 6. It lists the releases that EDGAR accepted after 9:30 AM. The output is similar to the following:

```
50 releases on Form 8-K, Item 2.02
                 accepted          items  event_day
2017-12-13 17:07:24-05:00      2.02,9.01 2017-12-14
2018-12-19 13:04:52-05:00      2.02,9.01 2018-12-19
2019-02-06 09:48:18-05:00 2.02,8.01,9.01 2019-02-06
2019-04-30 13:31:00-04:00      2.02,9.01 2019-04-30
2019-07-30 11:27:31-04:00      2.02,9.01 2019-07-30
2022-04-14 16:57:23-04:00           2.02 2022-04-18
```

Fifty filings from 2015 to 2025 report Item 2.02. Most are quarterly results, accepted at about 7:00 AM, before the open. Some fall between quarters, such as the guidance Lilly issued each December. Six arrived after the open: four during the session and two after the close. The two after the close belong to the next session.

Run Step 7. The output is similar to the following:

```
                mean  mean absolute  t-statistic  events
day 0        -0.0024         0.0390      -0.3130 46.0000
days -1 to 1  0.0045         0.0472       0.4844 46.0000
days 2 to 20  0.0061         0.0574       0.5724 46.0000

Ordinary day's surprise (median sigma): 0.0150
Ordinary days of variance in one earnings day: 11.4

Days 2 to 20:
                        mean    std  count
after a fall on day 0 0.0047 0.0758     23
after a rise on day 0 0.0075 0.0709     23
```

Forty-six of the 50 releases have a full estimation window. The four in 2015 came too soon after the price history starts. Two pairs of releases are less than 20 sessions apart, so their windows overlap. Exercise 6 asks whether that matters.

- **The direction was a coin toss.** On the event day, the abnormal return averaged −0.24%, with a t-statistic of −0.31. Good news and bad news were equally likely, as they should be if the price was an unbiased forecast.
- **The size was not small.** The mean absolute abnormal return on the event day was 3.90%, against 1.50% on an ordinary day. In variance, one earnings day carried as much as 11.4 ordinary days.
- **There was no drift.** From day 2 to day 20, the CAR averaged +0.61%, with a t-statistic of 0.57. After a fall it averaged +0.47%, and after a rise +0.75%. With 23 events in each group, a difference between them would need to exceed about 4 percentage points to stand out.

Lilly's price absorbed its earnings news within a day, and left no drift to trade. One stock with 46 events cannot settle the general question. The drift Ball and Brown (1968) and Bernard and Thomas (1989) documented is an average over thousands of companies, strongest in small ones. Martineau (2022) reports that among large companies it has been absent since about 2006. Other studies dispute that. Exercise 5 asks you to widen the test.

You know the variance number from the other side of the trade. An option that expires after an earnings release must price that day's extra variance. That is why implied volatility rises into a report and falls after it. If a month of 21 trading days includes one release, its variance is about 20 + 11.4 = 31.4 ordinary days instead of 21. That is 1.5 times as much, so a fair implied volatility is about √1.5 ≈ 1.22 times the volatility of a month without a report. Session 24 compares the move options priced with the move that followed.

## Exercises

1. Change the first stage from 10 years to 5 and to 15. How does the required growth change, and why does the terminal share move?
2. Value SPY with the Gordon model. Use its dividends over the 12 months before December 31, 2025, from `data.load_prices("SPY")`, and a discount rate of 8%. What dividend growth does the price imply?
3. Repeat Steps 1 to 4 for fiscal 2023, with the 10-K filed in February 2024. Did the required growth rise or fall over the year?
4. Replace the assumed equity risk premium with 4% and with 6%. Which input moves the answer more: the premium or the terminal growth?
5. Run the event study on five other large companies, for example AAPL, MSFT, JNJ, PG and XOM, and pool their events with Lilly's. Is the CAR from day 2 to day 20 distinguishable from zero? Does it differ after rises and after falls?
6. Lilly's releases of April 18 and April 28, 2022, are eight sessions apart, so the first one's window from day 2 to day 20 contains the second. Find the other pair less than 20 sessions apart, drop the earlier event of each pair, and rerun Step 7. Does any conclusion change?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 6: discounting, the growth a price implies, and an event study"
```

## Check your understanding

1. In a two-stage model whose two growth rates are equal, what must the value equal?

    <details><summary>Answer</summary>

    The Gordon value of that single stream: CF₀(1 + g) / (r − g). That is the module's known-answer test.

    </details>

1. Why run a discounted cash flow model backward?

    <details><summary>Answer</summary>

    Forward, it turns assumptions you chose into a value. Backward, it turns the market's price into the growth that price requires, which you can judge.

    </details>

1. EDGAR accepted a company's earnings release at 4:10 PM on a Friday. Which day's return carries the news?

    <details><summary>Answer</summary>

    The next session's, normally Monday's. Friday's close came before the news, so Friday's return cannot reflect it. A backtest that assigns the news to Friday trades on information before it existed.

    </details>

## Summary

- A value is a present value. The Gordon model is the constant-growth case, and the two-stage model's known answer.
- A reverse DCF turns a price into the growth it requires, which you can judge.
- On February 19, 2025, Lilly's price of $867.05 required free cash flow to grow 32.4% a year for ten years, at a 7.72% cost of equity.
- Across discount rates of 7% to 10% and terminal growth of 2% to 4%, that requirement ranged from 26% to 41% a year.
- The starting cash flow matters as much: 23.8% a year from operating cash flow less depreciation, and 20.9% from operating cash flow, which assumes no capital spending at all.
- A valuation must use only information public on its date. The fiscal 2025 figures arrived a year later.
- An earnings release's event day is the first session whose close could reflect it. EDGAR's acceptance time and the NYSE calendar decide it.
- Over 46 releases, Lilly's abnormal return on the event day averaged −0.24%, with a t-statistic of −0.31. Its mean absolute size was 3.90%, as much variance as 11.4 ordinary days.
- From day 2 to day 20, the CAR averaged +0.61%, with a t-statistic of 0.57. The price absorbed the news within a day, and left no drift to trade.

## Next session

In Session 7, you move from one company to a rule. You test whether ranking all US stocks by operating profitability, as Fama and French do, separates higher returns from lower ones. That rule is Candidate A.
