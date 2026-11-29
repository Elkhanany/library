# Session 6: Discounting and the expectations in a price

In this session, you value Eli Lilly on February 19, 2025, the day its fiscal 2024 10-K became public. You use only what was known that day: the filing's cash flows, the closing price and a discount rate estimated from returns before that date. Then you run the valuation backward. Instead of asking what Lilly is worth, you ask how fast its free cash flow had to grow to justify the price.

The question for the account: *what did the market expect from Lilly, and how sure could anyone be of it?*

## Objectives

- Write present-value, Gordon growth and two-stage discounted cash flow functions.
- Test the two-stage model against the Gordon formula, its known answer.
- Estimate a discount rate with the capital asset pricing model, from data available on the valuation date.
- Solve for the growth a market price implies, and measure how sensitive that answer is.

## Before you begin

- Complete Session 5.
- Allow about 2 hours.
- You create `edgelab/valuation.py`.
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

`implied_growth` uses SciPy's `brentq`, a root finder. It searches between −50% and +200% a year for the growth rate at which the model's value equals the market's. The model's value rises with g₁, so there is one answer in that range.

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

Assume 10 years of high growth, then 3% a year forever, roughly nominal economic growth. To solve for the first-stage growth, run Step 3. The output is similar to the following:

```
from free cash flow        0.3238
from operating cash flow   0.2086
Share of value after year 10: 0.823
```

To justify $783.86 billion at a 7.72% discount rate, Lilly's free cash flow had to grow 32.4% a year for ten years. That turns $3.76 billion into about $62 billion by 2034. Even then, 82.3% of the value comes after year 10, from the terminal assumption alone.

The answer depends on which cash flow you start from. Lilly's 2024 capital expenditure was unusually large. If it falls back, free cash flow rises toward operating cash flow, and the required growth drops to 20.9% a year. Which base is right is a judgment about the business, and the model cannot make it for you.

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

## Exercises

1. Change the first stage from 10 years to 5 and to 15. How does the required growth change, and why does the terminal share move?
2. Value SPY with the Gordon model. Use its dividends over the 12 months before December 31, 2025, from `data.load_prices("SPY")`, and a discount rate of 8%. What dividend growth does the price imply?
3. Repeat Steps 1 to 4 for fiscal 2023, with the 10-K filed in February 2024. Did the required growth rise or fall over the year?
4. Replace the assumed equity risk premium with 4% and with 6%. Which input moves the answer more: the premium or the terminal growth?

## Commit your work

```bash
git add edgelab tests notebooks
git commit -m "Session 6: discounting, two-stage DCF and the growth a price implies"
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

1. 82.3% of the value came after year 10. What does that tell you?

    <details><summary>Answer</summary>

    That the valuation rests mostly on the terminal growth rate and the discount rate, not on the ten-year forecast.

    </details>

## Summary

- A value is a present value. The Gordon model is the constant-growth case, and the two-stage model's known answer.
- A reverse DCF turns a price into the growth it requires, which you can judge.
- On February 19, 2025, Lilly's price of $867.05 required free cash flow to grow 32.4% a year for ten years, at a 7.72% cost of equity.
- Across discount rates of 7% to 10% and terminal growth of 2% to 4%, that requirement ranged from 26% to 41% a year.
- A valuation must use only information public on its date. The fiscal 2025 figures arrived a year later.

## Next session

In Session 7, you move from one company to a rule. You test whether ranking all US stocks by operating profitability, as Fama and French do, separates higher returns from lower ones. That rule is Candidate A.
