# Session 5: Read a business through its filings

## Module II: where hypotheses come from

Module II turns ideas from accounts, prices and relationships between assets into stated, testable candidates. By the end of the module, Sessions 5 to 9, you can:

- read a company's statements from SEC filings and check that they tie together;
- value a company on its filing date, and solve for the growth its price requires;
- measure how fast a price absorbs news, with an event study timed by the filing's acceptance;
- test a fundamental factor on survivorship-free sorted portfolios;
- test technical signals as statistical features, with no look-ahead;
- test two prices for cointegration before trading their spread.

The module closes with a checkpoint project at the end of Session 9.

In this session, you read Eli Lilly's annual report the way a quant does: as structured data, pulled from the SEC with edgartools. You check that the statements tie together, using the accounting identities as known-answer tests. Then you follow revenue down to free cash flow, and from there to dividends and buybacks.

Module II starts here. Module I measured what the account already owns. Module II asks where new hypotheses come from, starting with the business behind a price.

The question for the account: *how does Lilly turn revenue into cash for its shareholders, and did it in 2024?*

## Objectives

- Identify yourself to SEC EDGAR and download a 10-K with edgartools.
- Turn each financial statement into a tidy table.
- Check that the balance sheet balances and that the cash flow statement reconciles.
- Compute free cash flow, and compare it with what the company paid shareholders.
- Record the filing date, the conservative date by which the numbers were public.

## Before you begin

- Complete Session 4.
- Allow about 2 hours.
- edgartools was installed with the other libraries in Session 0. If your project predates Module II, run `pip install -e ".[dev]"` again.
- You create `edgelab/fundamentals.py`.
- The notebook is `notebooks/s05_read_the_filings.py`.

## Filings are data

US public companies file an annual report, the 10-K, with the Securities and Exchange Commission (SEC). Since 2009 the financial statements in it have also been filed as XBRL, a format that tags every number with a standard name. "Revenues", "NetIncomeLoss" and "PaymentsOfDividends" are tags in the US GAAP taxonomy, the official list of accounting concepts. Because the tags are standard, one program can read every company's statements.

The SEC serves these files free from its EDGAR system. Its fair-access policy asks every program to identify itself with a name and an email address. edgartools sends that identity with each request.

Three statements matter here:

- The **income statement** reports revenue and expenses over the year, ending in net income.
- The **balance sheet** reports what the company owns (assets) and owes (liabilities) on the last day of the year. Equity is the difference.
- The **cash flow statement** reports cash in and out over the year, in three groups: operating, investing and financing.

Net income is an accounting measure. Cash is what pays dividends. The cash flow statement connects the two.

## Write the statement reader

Create `edgelab/fundamentals.py`. The first two functions set your identity and find the 10-K for one fiscal year:

```python
import pandas as pd

STATEMENTS = {"income": "income_statement", "balance": "balance_sheet",
              "cash_flow": "cash_flow_statement"}


def set_identity(identity):
    from edgar import set_identity as _set_identity

    _set_identity(identity)


def annual_report(ticker, fiscal_year=None):
    from edgar import Company, Financials

    filings = Company(ticker).get_filings(form="10-K")
    for i in range(len(filings)):
        filing = filings[i]
        if fiscal_year is None or str(filing.period_of_report).startswith(str(fiscal_year)):
            return pd.Timestamp(filing.filing_date), Financials.extract(filing)
    raise ValueError(f"No 10-K for {ticker} with fiscal year {fiscal_year}.")
```

`annual_report` returns the filing date as well as the statements. The fiscal year ends on December 31, but the 10-K is filed weeks later. By the filing date, the audited statements were certainly public, so it is the conservative date for a backtest to use them.

The headline numbers often come out earlier. A company furnishes its earnings release on Form 8-K, usually one to four weeks before the 10-K. Lilly released its fiscal 2024 results on February 6, 2025, at 7:05 AM, and filed the 10-K on February 19. A backtest that waits for the 10-K is late but never early. Session 6 uses the filing date as the day of its valuation and measures how the price reacted to the earnings releases. Session 10 builds a whole module on that discipline.

edgartools returns each statement as a table with many columns, including rows that are only headings and rows that break a total into segments. Add a function to `edgelab/fundamentals.py` that keeps one row per reported line, and a function that finds a line by name:

```python
def statement(financials, which):
    df = getattr(financials, STATEMENTS[which])().to_dataframe()
    df = df[~df["dimension"].astype(bool) & ~df["abstract"].astype(bool)]
    periods = [c for c in df.columns if c[:4].isdigit()]
    out = df[["concept", "standard_concept", "label"] + periods].copy()
    out["concept"] = out["concept"].str.replace(r"^[A-Za-z\-]+_", "", regex=True)
    out.columns = ["concept", "standard", "label"] + [c[:10] for c in periods]
    return out.reset_index(drop=True)


def line(table, name, period, occurrence=0):
    rows = table[(table["standard"] == name) | (table["concept"] == name)]
    if len(rows) <= occurrence:
        raise KeyError(f"No line named {name!r} (occurrence {occurrence}).")
    return float(rows.iloc[occurrence][period])


def _has(table, name):
    return bool(((table["standard"] == name) | (table["concept"] == name)).any())
```

`line` accepts either the XBRL concept or edgartools' standard name. Companies tag the same idea differently: one company's revenue is `Revenues` and another's is `RevenueFromContractWithCustomerExcludingAssessedTax`. edgartools maps both to the standard name `Revenue`, so code written against standard names works across companies.

To load the 10-K, set the `EDGAR_IDENTITY` environment variable to your own name and email address, then run Step 1 of the notebook:

```python
FU.set_identity(os.environ.get("EDGAR_IDENTITY", "Your Name your.email@example.com"))
filed, fin = FU.annual_report("LLY", 2024)
print("Filed with the SEC on", filed.date())
income = FU.statement(fin, "income")
balance = FU.statement(fin, "balance")
cash = FU.statement(fin, "cash_flow")
```

The output is the following:

```
Filed with the SEC on 2025-02-19
```

To read the income statement in billions of dollars, run Step 2. The output is similar to the following:

```
                                                    2024-12-31  2023-12-31
label
Revenue (Note 2)                                       45.0430     34.1240
Cost of sales                                           8.4180      7.0820
Research and development                               10.9910      9.3130
Marketing, selling, and administrative                  8.5940      7.4030
Acquired in-process research and development            3.2800      3.8000
Asset impairment, restructuring, and other spec...      0.8610      0.0680
Other—net, (income) expense (Note 18)                   0.2190     -0.0970
Costs, expenses, and other                             32.3620     27.5700
Income before income taxes                             12.6800      6.5550
Income taxes (Note 14)                                  2.0900      1.3140
Net income                                             10.5900      5.2400
```

Revenue grew 32%, from $34.12 billion to $45.04 billion, and net income doubled. Research and development took $10.99 billion, a quarter of revenue. Acquired in-process research and development, $3.28 billion, is the cost of buying drug candidates from other companies before they reach the market.

## Check that the statements tie together

Accounting identities are known-answer tests that the company has already passed. If your reader fails them, the bug is in your reader. Add two checks to `edgelab/fundamentals.py`:

```python
def balance_check(balance, period):
    assets = line(balance, "Assets", period)
    if _has(balance, "Liabilities"):
        liabilities = line(balance, "Liabilities", period)
    else:
        liabilities = (line(balance, "LiabilitiesCurrent", period)
                       + line(balance, "LiabilitiesNoncurrent", period))
    equity_name = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
    equity = line(balance, equity_name if _has(balance, equity_name) else "StockholdersEquity", period)
    return {"assets": assets, "liabilities": liabilities, "equity": equity,
            "gap": assets - liabilities - equity}


def cash_check(cash_flow, period):
    op = line(cash_flow, "NetCashProvidedByUsedInOperatingActivities", period)
    inv = line(cash_flow, "NetCashProvidedByUsedInInvestingActivities", period)
    fin = line(cash_flow, "NetCashProvidedByUsedInFinancingActivities", period)
    fx_name = "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
    fx = line(cash_flow, fx_name, period) if _has(cash_flow, fx_name) else 0.0
    change = line(cash_flow, "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
                             "PeriodIncreaseDecreaseIncludingExchangeRateEffect", period)
    levels = cash_flow[cash_flow["concept"].str.startswith("CashCashEquivalentsRestrictedCash")
                       & ~cash_flow["concept"].str.contains("PeriodIncreaseDecrease")]
    begin, end = float(levels.iloc[0][period]), float(levels.iloc[-1][period])
    return {"operating": op, "investing": inv, "financing": fin, "fx": fx,
            "change": change, "begin": begin, "end": end,
            "flow_gap": op + inv + fin + fx - change, "level_gap": change - (end - begin)}
```

The balance check uses the identity assets = liabilities + equity. Lilly reports current and noncurrent liabilities but no total, so the function adds the two when there is no `Liabilities` line.

The cash check uses two identities. The three groups of cash flow plus the exchange-rate effect must equal the change in cash. That change must also equal ending cash minus beginning cash. Both use the same concept name for beginning and ending cash, so the function takes the first and last rows in statement order.

To test both checks on a small statement with known numbers, run:

```bash
pytest tests/test_fundamentals.py
```

To run the checks on Lilly, run Steps 3 and 4. The output, in billions of dollars, is similar to the following:

```
             2024-12-31  2023-12-31
assets          78.7149     64.0063
liabilities     64.4433     53.1426
equity          14.2716     10.8637
gap              0.0000      0.0000
           2024-12-31  2023-12-31
operating      8.8179      4.2401
investing     -9.3015     -7.1527
financing      1.2301      3.4956
fx            -0.2967      0.1686
change         0.4498      0.7516
begin          2.8186      2.0670
end            3.2684      2.8186
flow_gap       0.0000      0.0000
level_gap      0.0000      0.0000
```

Every gap is zero, in both years. Your reader takes the right numbers from the right rows.

The balance sheet also says something about the business. Equity is $14.27 billion against $78.71 billion of assets: Lilly finances most of its assets with liabilities, not with shareholders' money. Equity is small partly because buybacks and dividends have returned much of the company's past earnings to shareholders.

## Follow revenue to cash for shareholders

**Free cash flow** is operating cash flow minus capital expenditure: the cash the business generates after paying for the factories and equipment it needs. It is what is available for dividends and buybacks without borrowing. Add the last function to `edgelab/fundamentals.py`:

```python
def shareholder_cash(income, cash_flow, period):
    revenue = line(income, "Revenue", period)
    net_income = line(income, "NetIncome", period)
    operating = line(cash_flow, "NetCashProvidedByUsedInOperatingActivities", period)
    capex = line(cash_flow, "CapitalExpenses", period)
    dividends = line(cash_flow, "CommonDividendsPaid", period)
    buybacks = line(cash_flow, "PaymentsForRepurchaseOfCommonStock", period)
    fcf = operating + capex
    return pd.Series({
        "revenue": revenue,
        "net income": net_income,
        "net margin": net_income / revenue,
        "operating cash flow": operating,
        "capital expenditure": -capex,
        "free cash flow": fcf,
        "dividends paid": -dividends,
        "buybacks": -buybacks,
        "paid out / free cash flow": -(dividends + buybacks) / fcf,
    })
```

The cash flow statement reports money paid out as negative numbers. The function flips the signs, so every line in the summary reads as a positive amount. It finds dividends by edgartools' standard name, `CommonDividendsPaid`, because companies tag them differently: Lilly as `PaymentsOfDividends`, Pfizer as `PaymentsOfOrdinaryDividends`.

Before you run Step 5, write a prediction in your journal: in 2024, did Lilly pay its shareholders more or less than its free cash flow?

To follow the cash, run Step 5. The output is similar to the following:

```
                           2024-12-31  2023-12-31
revenue                       45.0427     34.1241
net income                    10.5900      5.2404
net margin                     0.2351      0.1536
operating cash flow            8.8179      4.2401
capital expenditure            5.0578      3.4476
free cash flow                 3.7601      0.7925
dividends paid                 4.6804      4.0693
buybacks                       2.5000      0.7500
paid out / free cash flow      1.9096      6.0811
```

Follow the 2024 column down:

- Of $45.04 billion of revenue, $10.59 billion became net income: a 23.5% margin.
- Operating cash flow was $8.82 billion, $1.77 billion less than net income. Receivables and inventories grew, which is cash tied up by fast growth.
- Capital expenditure took $5.06 billion, up from $3.45 billion in 2023.
- That left $3.76 billion of free cash flow.
- Lilly paid out $7.18 billion: $4.68 billion in dividends and $2.50 billion in buybacks. That is 1.91 times free cash flow.

The difference came from financing: the financing line in Step 4 is a net inflow of $1.23 billion, after paying for the dividends and buybacks. In 2023 the payout was 6.08 times free cash flow. For two years, Lilly paid shareholders more than its business generated in free cash, and financed the rest.

From the outside, the dividend kept rising and buybacks grew. Only the free cash flow shows that borrowing paid for part of them.

### What free cash flow leaves out

Operating cash flow minus capital expenditure is the textbook definition, and the one this workshop uses. For a drug company it leaves out two large uses of cash. Lilly buys drug candidates from other companies before they reach the market, as **acquired in-process research and development**. Net income counts that cost as an expense, but the cash flow statement adds it back in operating cash flow and reports the payment under investing. Lilly also buys whole companies. To see both, run Step 6. The output is similar to the following:

```
free cash flow                 3.7601
purchases of in-process R&D    3.3458
acquisitions of businesses     0.9477
free cash flow after both     -0.5334
dtype: float64
```

After paying for the drugs and companies it bought, Lilly's 2024 free cash flow was −$0.53 billion. Which definition is right depends on the question. Buying pipelines is part of how a large drug company stays in business, so for valuation the stricter number is the more honest one. Session 6 uses the textbook definition and shows how much the answer depends on that choice.

## Exercises

1. Run Steps 2 to 6 for fiscal 2025 with `FU.annual_report("LLY", 2025)`, and set `P, P0 = "2025-12-31", "2024-12-31"`. When was it filed, and how did free cash flow change?
2. Run the same checks on Pfizer (PFE), which also files a 10-K under US accounting rules. Then try Merck (MRK). Which check fails, and why? Extend `balance_check` to use the reported total of liabilities and equity, `LiabilitiesAndStockholdersEquity`, when no total for liabilities exists. Novo Nordisk is harder: it files a 20-F under international accounting standards, in Danish kroner, so the US concept names do not apply.
3. Find the revenue lines for single products. They are in the income statement's dimensional rows, which `statement` drops. Read them from `fin.income_statement().to_dataframe()` where `dimension` is true.
4. Compute capital expenditure as a share of revenue for 2023 and 2024. What does the change say about the company's plans?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 5: statements from SEC filings, identity checks and free cash flow"
```

## Check your understanding

1. Why does a backtest use a 10-K's filing date rather than the end of its fiscal year?

    <details><summary>Answer</summary>

    Nobody outside the company had the numbers at the fiscal year end. By the filing date they were certainly public. The earnings release on Form 8-K usually came a few weeks earlier, so the filing date is late but never early.

    </details>

1. In 2024, Lilly's net income was $10.59 billion and its operating cash flow $8.82 billion. Give one reason operating cash flow can be lower.

    <details><summary>Answer</summary>

    Growing working capital: Lilly's receivables and inventories grew, which ties up cash that net income counts as earned.

    </details>

1. The balance check returns a gap of zero. What does that verify?

    <details><summary>Answer</summary>

    That your reader took the right rows and columns. The company's own statements balance by construction, so a nonzero gap would be a bug in your code.

    </details>

## Summary

- 10-K statements are XBRL data. edgartools reads them from SEC EDGAR, which requires you to identify yourself.
- The filing date, February 19, 2025 for Lilly's fiscal 2024 report, is the conservative date by which the numbers were public. The earnings release on Form 8-K came 13 days earlier.
- The balance sheet balanced and the cash flows reconciled to the dollar, in both years.
- In 2024, Lilly turned $45.04 billion of revenue into $3.76 billion of free cash flow and paid shareholders $7.18 billion, 1.91 times as much.
- After $3.35 billion for acquired in-process research and development and $0.95 billion for acquisitions, free cash flow was −$0.53 billion.

## Next session

In Session 6, you value Lilly on its filing date. You run a discounted cash flow model backward, from the market price to the growth in free cash flow that the price required.
