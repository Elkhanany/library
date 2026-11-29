# Session 20: Kelly, leverage, margin and regulation

In this session, you decide how large the portfolio should be. Session 19 chose shapes: how to split the account among its holdings. This session chooses the size: whether to hold less than the account's capital, all of it, or more, with borrowed money. You start with one bet and Kelly's criterion for the stake that maximizes long-run growth. You measure how much leverage Kelly would put on SPY, and what estimating the mean costs anyone who follows it. You solve for the Kelly weights of SPY and Candidate B with cvxpy, then check them against the margin rules a US broker must apply. Module IV ends with a draft decision memo: SPY plus Candidate B, sized three ways, against three simple alternatives.

The question for the account: *how much leverage, if any, should it carry, and how much do the rules allow?*

## Objectives

- Compute the growth of a bet exactly and with the quadratic approximation, and find the Kelly fraction.
- Compute the Kelly leverage for SPY from a plug-in estimate and from two posteriors.
- Derive what estimating the mean costs a Kelly bettor, and the best fraction of Kelly to bet.
- Solve the many-asset Kelly problem with cvxpy, under a cap on gross exposure.
- Compute Regulation T and portfolio margin requirements for a set of positions.
- Draft the decision memo: three sizings, each with VaR, expected shortfall and stress tests, against three simple alternatives.

## Before you begin

- Complete Session 19.
- Allow about 3 hours.
- You create `edgelab/sizing.py`. The notebook also uses `positions.vol_targeted` from Session 16 and `risk.historical_var` and `risk.historical_es` from Session 17.
- The notebook is `notebooks/s20_sizing.py`.

## The growth of one bet

A bet wins b for every unit staked with probability p, and loses the stake otherwise. If you stake a fraction f of your wealth every time, your wealth after n bets is the product of n factors, each 1 + bf or 1 − f. Its long-run growth rate per bet is the expected log of one factor:

g(f) = p·ln(1 + bf) + (1 − p)·ln(1 − f)

Kelly (1956) showed that the stake maximizing g is f* = p − (1 − p)/b. Any other fixed stake grows more slowly in the long run, and a stake far enough above f* shrinks your wealth even though each bet has a positive expected value.

The log has a quadratic approximation, ln(1 + x) ≈ x − x²/2. Write X for one bet's payoff per unit staked. Then g(f) ≈ f·E[X] − f²·E[X²]/2, which is maximized at f = E[X]/E[X²]. For small stakes the two agree closely, and for large ones they drift apart.

Create `edgelab/sizing.py` and start it with the three functions:

```python
import numpy as np
import pandas as pd


def kelly_growth(f, p, b):
    return float(p * np.log1p(b * f) + (1 - p) * np.log1p(-f))


def kelly_fraction(p, b):
    return p - (1 - p) / b


def quadratic_growth(f, p, b):
    m1 = p * b - (1 - p)
    m2 = p * b ** 2 + (1 - p)
    return float(f * m1 - f ** 2 * m2 / 2)
```

Read `test_discrete_kelly_known_answer`. A bet that wins 1.2 with probability 0.55 has a Kelly fraction of 0.175. The test requires growth rates of 0.013710 at half Kelly, 0.018274 at full Kelly and −0.000991 at twice Kelly, to six decimal places. `test_kelly_fraction_is_the_maximum` searches a grid of 5,001 stakes and requires the best one to be within 0.001 of f*.

To compare the exact and approximate growth, run Step 1. The output is similar to the following:

```
Kelly fraction: 0.1750  (the quadratic approximation's optimum: 0.1691)
             stake  exact growth  quadratic growth
half Kelly  0.0875        0.0137            0.0136
full Kelly  0.1750        0.0183            0.0177
twice Kelly 0.3500       -0.0010           -0.0026
```

Twice Kelly loses money in the long run, although every single bet has an expected profit of 21 cents per dollar staked. Half Kelly keeps 75% of the maximum growth, with half the stake. The quadratic approximation is close at half Kelly and less so at twice. The rest of this session uses the quadratic form, because asset returns over short periods are small.

## How much leverage Kelly puts on SPY

For an asset with mean excess return μ and volatility σ, held with leverage L and the rest financed at the risk-free rate, the quadratic form gives a growth over cash of g(L) = L·μ − L²σ²/2. It peaks at

L* = μ/σ² = SR/σ,

where SR is the Sharpe ratio. Session 2 found this number by searching: 3.86 for SPY, financed at 2%.

That number assumes μ is known. It is the mean of one decade, and Module I showed how uncertain such a mean is. Session 13 dealt with the same problem for Candidate B by combining the estimate with a prior. Do the same here, with two priors:

- **Skeptical:** a normal prior centered on zero, with a standard deviation of 0.5, as in Module III.
- **History:** the market's own Sharpe ratio over 1963 to 2014, the 51 years before the window, with a standard error of 1/√51.4.

Before you run Step 2, write in your journal the leverage you expect Kelly to recommend for SPY under each prior. Then run it. The output is similar to the following:

```
SPY over cash, 11.0 years: mean 0.1222, volatility 0.1779, Sharpe 0.6866
The market over cash, 1963-2014 (51.4 years): Sharpe 0.3915
                            Sharpe used  full Kelly leverage  half Kelly leverage
plug-in (2015-2025 only)         0.6866               3.8588               1.9294
skeptical prior, N(0, 0.5)       0.5032               2.8278               1.4139
prior from 1963-2014             0.4433               2.4916               1.2458
```

On this decade alone, Kelly recommends 3.86 times leverage. With either prior it recommends about 2.5 to 2.8 times, and half Kelly about 1.25 to 1.4 times. Session 2 showed what 3 times leverage did over this window: a maximum drawdown of 76%. Thorp (2006) and MacLean, Thorp and Ziemba (2011) describe practitioners betting a fraction of Kelly for that reason. The next step shows a second reason.

## What estimating the mean costs

Suppose the true Sharpe ratio is s and the volatility σ is known. You estimate the mean from T years of data, so your estimate μ̂ has a standard error of σ/√T. You then stake c times the plug-in Kelly leverage, c·μ̂/σ². Because μ̂ is random, so is the stake. Averaging the growth over the possible estimates gives

E[g] = c·s² − c²·(s² + 1/T)/2.

The first term is what a better estimate earns. The second is what the estimate's noise costs: 1/T is the variance of an estimated Sharpe ratio. The best fraction is

c* = s² / (s² + 1/T),

the share of the estimate's variance that is signal. It has the same form as the weight on the data in Session 13's posterior. With perfect knowledge, T is infinite and c* is 1. With one decade of data, full Kelly is too much.

Add the formulas and a simulation that checks them to `edgelab/sizing.py`:

```python
def growth_rate(weights, mu, cov):
    w = np.asarray(weights, dtype=float)
    return float(np.asarray(mu) @ w - 0.5 * w @ np.asarray(cov) @ w)


def plug_in_growth(sharpe, years, fraction=1.0):
    s2 = sharpe ** 2
    return float(fraction * s2 - fraction ** 2 * (s2 + 1 / years) / 2)


def best_fraction(sharpe, years):
    return sharpe ** 2 / (sharpe ** 2 + 1 / years)


def simulate_plug_in(sharpe, vol, years, fraction=1.0, n=100_000, seed=0):
    rng = np.random.default_rng(seed)
    mu = sharpe * vol
    mu_hat = rng.normal(mu, vol / np.sqrt(years), n)
    f = fraction * mu_hat / vol ** 2
    g = f * mu - 0.5 * f ** 2 * vol ** 2
    return {"mean growth": float(g.mean()), "share losing": float((g < 0).mean())}
```

`test_simulated_plug_in_growth_matches_the_formula` runs 400,000 simulated investors at half, full and twice Kelly. It requires their average growth to match the formula within 1%. The first version of this test required agreement within 0.0005 at every fraction, and it failed at twice Kelly. There, each investor's growth varies so much that 400,000 draws still leave a standard error of about 0.0006. The simulation landed 0.0014 from the formula: within chance, and outside the tolerance. A tolerance must be at least as wide as the noise it tests through.

Run Step 3. It takes the posterior Sharpe ratio from the history prior, 0.4433, as the truth, and T as the 11 years of the window. The output is similar to the following:

```
True Sharpe 0.4433, estimated from 11.0 years. Best fraction of plug-in Kelly: 0.6832
                      formula  simulated  share with negative growth
0.25 x plug-in Kelly   0.0401     0.0401                      0.0707
0.50 x plug-in Kelly   0.0623     0.0623                      0.0708
0.68 x plug-in Kelly   0.0671     0.0671                      0.0731
1.00 x plug-in Kelly   0.0527     0.0526                      0.1419
2.00 x plug-in Kelly  -0.1823    -0.1828                      0.5707
Growth with the true mean known, full Kelly: 0.0983
```

With the true mean known, full Kelly would grow at 9.83% a year over cash. With the mean estimated from 11 years, full plug-in Kelly grows at 5.27% on average, and 14% of the simulated investors face negative growth. The best fraction is 0.68, and half Kelly comes close to it. Twice plug-in Kelly loses 18% a year on average, and 57% of investors lose. At small fractions, 7% still lose: the investors whose estimate came out negative and who bet against SPY.

## Kelly for SPY and Candidate B together

For several holdings with mean excess returns μ and covariance matrix Σ, the growth over cash is μᵀw − ½·wᵀΣw. It peaks at w = Σ⁻¹μ. A fraction c of Kelly maximizes μᵀw − wᵀΣw/(2c), which gives c·Σ⁻¹μ.

The rules cap leverage, so the problem needs a constraint, and cvxpy can solve it. Each unit of weight in SPY is one dollar of gross exposure per dollar of capital. A unit of weight in Candidate B averaged 0.69, because its long and short positions are each smaller than its capital. Add the solver to `edgelab/sizing.py`:

```python
def kelly_weights(mu, cov, fraction=1.0, max_gross=None, gross_per_unit=None, long_only=True):
    import cvxpy as cp

    n = len(mu)
    w = cp.Variable(n)
    scale = (np.ones(n) if gross_per_unit is None
             else gross_per_unit.reindex(mu.index).to_numpy(dtype=float))
    cons = [w >= 0] if long_only else []
    if max_gross is not None:
        cons.append(scale @ cp.abs(w) <= max_gross)
    objective = mu.to_numpy() @ w - cp.quad_form(w, cov.to_numpy()) / (2 * fraction)
    cp.Problem(cp.Maximize(objective), cons).solve(solver=cp.CLARABEL)
    return pd.Series(np.asarray(w.value).ravel(), index=mu.index)
```

`test_unconstrained_kelly_weights_are_the_inverse_covariance_times_the_means` checks the solver against Σ⁻¹μ. It also checks that half Kelly is exactly half. `test_gross_cap_binds` gives the solver a cap it must hit, and requires the gross exposure to equal it.

Step 4 uses two sets of means. The **sample means** are SPY's and B's averages from February 2016 to December 2025. The **posterior means** use the history prior for SPY, and Session 13's posterior Sharpe ratio for B: 0.3461 over cash, after costs, from 2007 to 2025. Run Step 4. The output is similar to the following:

```
B's gross exposure per unit of weight, on average: 0.6877
                                SPY      B  gross exposure  growth over cash
full Kelly, sample means     5.8517 2.0607          7.2687            0.0274
full Kelly, posterior means  2.8165 6.4338          7.2408            0.1494
half Kelly, posterior means  1.4083 3.2169          3.6204            0.1121
half Kelly, posterior, Reg T 1.1288 1.2669          2.0000            0.0801
```

The growth column assumes the posterior means are true.

- **Kelly wants a lot of B.** B's volatility is 5% a year and its correlation with SPY is near zero. Even a modest expected return then calls for a large weight: 6.4 times the account under the posterior means.
- **The sample means overbet SPY.** They put 5.85 times the account in SPY. If the posterior means are right, that portfolio grows at only 2.74% a year over cash, against 14.94% for Kelly on the posterior.
- **Regulation T caps gross exposure at about twice equity.** Under that cap, half Kelly holds 1.13 times the account in SPY and 1.27 in B, and grows at 8.01% a year over cash on the posterior means.

All of these growth rates inherit Step 3's lesson: the means are estimates. B's posterior also rests heavily on one crisis, 2008.

## The margin rules

Leverage in a US brokerage account is limited by two sets of rules.

- **Regulation T**, the Federal Reserve's rule for credit from brokers, sets the initial requirement. You must put up equity of 50% of the value of each new long position. A short sale requires 150% of its value, which is the sale's proceeds plus 50%. In equity terms, both need 50% of position value.
- **FINRA Rule 4210** sets the maintenance minimum, which must hold every day after the trade. For shares priced at $5 or more, the equity must be at least 25% of long value, and the greater of $5 a share or 30% of short value. Brokers often require more, as a house requirement.

**Portfolio margin** replaces those fixed percentages with a stress test, under paragraph (g) of the same FINRA rule. Each position is revalued at ten equidistant points across a range of price moves, and the requirement is the largest theoretical loss. The ranges are:

- +6% to −8% for a high-capitalization, broad-based market index;
- ±10% for any other broad-based market index;
- ±15% for an equity security or a narrow-based index.

FINRA's interpretation of the rule sets a minimum equity for a portfolio margin account: $100,000 at a firm with full real-time intraday monitoring, and $150,000 at a firm with only partial monitoring. Brokers may require more, and at least one large broker asks for $125,000 to open such an account. The workshop's account started at $100,000, which is right at the threshold. The ledger from Session 1 was worth $399,448.78 at the end of 2025, well above it. The tables below are per $100,000 of equity.

Add both calculations to `edgelab/sizing.py`. The portfolio margin function is simplified. It treats SPY as a high-capitalization index and every other ETF as an equity security, and it allows no offsets between positions. The clearing house's real method allows some, so this version overstates the requirement.

```python
PM_RANGES = {
    "high-cap broad-based index": (0.08, 0.06),
    "non-high-cap broad-based index": (0.10, 0.10),
    "equity or narrow-based index": (0.15, 0.15),
}


def reg_t(positions):
    long = positions.clip(lower=0).sum()
    short = -positions.clip(upper=0).sum()
    return {"long": float(long), "short": float(short),
            "initial": float(0.5 * (long + short)),
            "maintenance": float(0.25 * long + 0.30 * short)}


def portfolio_margin(positions, classes, points=10):
    total = 0.0
    for ticker, value in positions.items():
        down, up = PM_RANGES[classes[ticker]]
        moves = np.linspace(-down, up, points)
        total += float(max(0.0, -(value * moves).min()))
    return total
```

`test_reg_t_and_portfolio_margin` holds $100,000 of SPY and is short $20,000 of TLT. Regulation T requires $60,000 of initial equity. Portfolio margin requires $11,000: SPY's loss in an 8% fall plus the short's loss in a 15% rise.

Step 5 sets the three sizings for the memo:

- **SPY 80%, sleeve 20%.** A modest sleeve, chosen in advance rather than optimized, that a cash account can almost always hold.
- **Risk parity.** Session 19's shape for SPY and B, with no leverage.
- **Half Kelly within Regulation T.** The last row of Step 4.

For each month-end from January 2016 to November 2025, Step 5 builds each sizing's ETF positions from B's actual weights that month. It then computes what each rule would require. Run Step 5. The output is similar to the following:

```
                           SPY      B
SPY 80%, sleeve 20%     0.8000 0.2000
risk parity             0.2486 0.7514
half Kelly within Reg T 1.1288 1.2669

Per $100,000 of equity, over the 119 month-ends from January 2016 to November 2025.
The last three columns are the largest requirement in any month.
                         average long  largest long  months long > equity  Reg T initial  maintenance  portfolio margin
SPY 80%, sleeve 20%            88,936       102,548                     3         51,274       25,637             9,381
risk parity                    58,435       109,572                     3         54,786       27,393            13,187
half Kelly within Reg T       169,487       255,711                   117        127,855       63,928            27,911
```

- **The two unlevered sizings still borrowed, briefly.** In 3 of 119 months, B's long positions plus SPY added up to more than the account. A cash account cannot hold that. Either the sleeve's longs must be capped, or the account needs margin.
- **Half Kelly broke the rule it was built to respect.** Its cap used B's average gross exposure, 0.69 per unit. In January 2018, B was long all five ETFs, with a gross exposure of 1.13 per unit. The portfolio then needed $127,855 of initial equity per $100,000 of capital. A cap on the average is not a cap on every month.
- **Portfolio margin asked for far less.** The largest requirement for half Kelly was $27,911, a fifth of Regulation T's. Portfolio margin would have allowed much more leverage. That is a danger as much as a benefit.

## The draft memo

The memo compares the three sizings with three simple alternatives, which the plan fixed before any results. They are: hold SPY, hold the equal-weight S&P 500 (RSP), and hold SPY at a target volatility of 15%. The last is Session 16's `positions.vol_targeted`. Candidate B is charged Session 13's costs: 5 basis points on every dollar traded, and no interest on short proceeds. Borrowing is charged the risk-free rate, which is less than a broker charges.

Two cautions belong in the memo. The risk parity and Kelly weights were fitted on the same months they are measured on, so their statistics are in sample. Session 19's walk-forward test was the out-of-sample check. Also, VaR and ES at 95% from 119 months rest on the worst six months, so they are rough.

Run Step 6. It shows the window's returns, then the one-month VaR and ES at 95% from Session 17's functions. The output is similar to the following:

```
Months: 2016-02-29 to 2025-12-31 (119)
                         mean (annual)  volatility (annual)  Sharpe  max drawdown
SPY 80%, sleeve 20%             0.1294               0.1211  0.8826       -0.1846
risk parity                     0.0568               0.0546  0.6343       -0.0916
half Kelly within Reg T         0.1753               0.1845  0.8282       -0.2381
hold SPY                        0.1557               0.1501  0.8869       -0.2393
hold RSP (equal weight)         0.1295               0.1655  0.6454       -0.2668
SPY at 15% volatility           0.1552               0.1498  0.8859       -0.1865

One-month losses at 95%
                           VaR     ES
SPY 80%, sleeve 20%     0.0616 0.0738
risk parity             0.0213 0.0337
half Kelly within Reg T 0.0740 0.1167
hold SPY                0.0701 0.0925
hold RSP (equal weight) 0.0696 0.1037
SPY at 15% volatility   0.0659 0.0824
```

Then run Step 7, which replays three crises. The 2008 replay uses prices from before the window, spliced as in Session 13. The output is similar to the following:

```
                         Sep 2008 to Feb 2009  Feb to Mar 2020    2022
SPY 80%, sleeve 20%                   -0.3380          -0.1594 -0.1389
risk parity                           -0.0717          -0.0602 -0.0234
half Kelly within Reg T               -0.4079          -0.2381 -0.1856
hold SPY                              -0.4180          -0.1942 -0.1818
hold RSP (equal weight)               -0.4658          -0.2527 -0.1162
SPY at 15% volatility                 -0.1833          -0.1023 -0.1475
```

Read the two tables together.

- **Holding SPY had the highest Sharpe ratio in the window, 0.887.** SPY at 15% volatility (0.886) and SPY with a 20% sleeve (0.883) are indistinguishable from it.
- **The 20% sleeve bought smaller losses at the same Sharpe ratio.** Its volatility was 12.1% against 15.0%, its expected shortfall 7.4% against 9.3%, and its 2008 loss 33.8% against 41.8%.
- **Risk parity was safest and earned least.** It is three-quarters B, and B's Sharpe ratio over this decade was 0.16. Its 2008 loss was 7.2%.
- **Half Kelly earned most and lost most.** It needed margin in 117 of 119 months, had the worst expected shortfall, 11.7%, and lost 40.8% in the 2008 replay.
- **Volatility targeting more than halved the losses of 2008 and early 2020, with no sleeve at all.** SPY at 15% volatility lost 18.3% in the 2008 replay, against 41.8% for SPY, and 10.2% in early 2020, against 19.4%. It cut exposure as volatility rose. In the slower decline of 2022 it helped less: 14.8% against 18.2%. It is the alternative every sizing with B has to beat in a crisis.

Hold SPY is a passing outcome. Nothing in these tables forces a change, and the memo may recommend none.

Write the draft in your journal, in `research/memo_draft.md`, using this outline:

```markdown
# Decision memo, draft

## Recommendation
The holdings and their sizes, in one sentence. "Hold SPY" is an allowed answer.

## Evidence
Which candidates passed Session 13's rule, with their posteriors and the
years a track record would need to prove them.

## Sizing
The three sizings considered, and why one was chosen. Leverage, and the margin it needs.

## Risk
Expected range of returns, with its uncertainty. VaR and expected shortfall.
The three stress replays.

## Against the simple alternatives
Hold SPY, hold RSP, and SPY at 15% volatility, on the same measures.

## Kill criteria
The results, written now, that would make you close each holding.
```

## Exercises

1. Rerun Step 3 with T = 50 years. What is the best fraction of plug-in Kelly now, and why?
2. In Step 4, cap the gross exposure using B's largest gross per unit, 1.13, instead of its average. What are the half-Kelly weights, and do they respect Regulation T in every month?
3. Charge the half-Kelly sizing a borrowing rate of the risk-free rate plus 1.5 points on every dollar above the account's equity. How much of its extra return survives?
4. Classify EFA as a non-high-capitalization broad-based index (±10%) in Step 5. How much does the largest portfolio margin requirement fall?
5. Replace the 20% sleeve with 10% and 30%. Where does the Sharpe ratio peak, and how does the 2008 loss change?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 20: Kelly sizing, estimation error, margin rules and the draft memo"
```

## Check your understanding

1. Every bet at twice Kelly has a positive expected value. Why does wealth shrink?

    <details><summary>Answer</summary>

    Long-run wealth depends on the expected log of each factor, not the expected factor. At twice Kelly the losses, each a fall of 35% of wealth, cost more in log terms than the wins add. For p = 0.55 and b = 1.2, the growth rate is −0.000991 per bet.

    </details>

1. Why is the best fraction of plug-in Kelly less than 1 when the mean is estimated from 11 years?

    <details><summary>Answer</summary>

    The stake is proportional to the estimated mean, so the estimate's noise becomes noise in the stake. Overbetting costs more growth than underbetting by the same amount. With a Sharpe ratio of 0.44 and 11 years of data, the best fraction is s²/(s² + 1/T) = 0.68.

    </details>

1. Half Kelly was capped at twice equity, using B's average gross exposure. Why did it still need $127,855 of initial equity per $100,000 in one month?

    <details><summary>Answer</summary>

    The cap used B's average gross exposure per unit, 0.69. In January 2018, B was long all five ETFs, at 1.13 per unit, so the portfolio's gross exposure rose above twice equity. A rule must hold in every month, so the cap must use the worst month, or be enforced when the positions are set.

    </details>

## Summary

- For a bet that wins 1.2 with probability 0.55, the Kelly fraction is 0.175. Growth per bet is 0.013710 at half Kelly, 0.018274 at full and −0.000991 at twice.
- On 2015 to 2025 alone, Kelly leverage for SPY was 3.86. With a skeptical prior it was 2.83, and with a prior from 1963 to 2014 it was 2.49.
- With the mean estimated from 11 years, full plug-in Kelly grew at 5.27% a year instead of 9.83%. The best fraction was 0.68, and twice Kelly lost 18% a year.
- Half Kelly on posterior means, capped at twice equity, held 1.13 times the account in SPY and 1.27 in Candidate B. It still breached Regulation T in its most exposed month, needing $127,855 per $100,000.
- From February 2016 to December 2025, holding SPY had a Sharpe ratio of 0.887. SPY with a 20% sleeve had 0.883, with lower volatility and a 2008 loss of 33.8% instead of 41.8%.
- SPY held at 15% volatility lost 18.3% in the 2008 replay. It is the simple alternative that every sizing with B has to beat in a crisis.

## Module IV checkpoint

Finish the draft memo in `research/memo_draft.md`, for feedback only:

- SPY plus Candidate B, sized three ways;
- for each sizing, VaR and expected shortfall, and the three stress replays;
- a comparison with the three simple alternatives: hold SPY, hold RSP, and SPY at 15% volatility;
- the sizing you would choose today, and why. "Hold SPY" is an allowed answer.

Exchange drafts with a partner. Each of you writes three questions the other's memo does not answer, and adds them to your own journal. The memo stays a draft until Session 31, after Module V has priced options and Module VII has stressed the portfolio.

## Next session

Module V begins: options as dynamic exposures. In Session 21, you replicate an option's payoff with stock and cash, and price it on a binomial tree with QuantLib. SPY's options are American and SPY pays dividends, so you also learn when early exercise pays.
