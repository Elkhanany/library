# Session 19: Allocation and constrained optimization

In this session, you decide how to split the account among the holdings that survived Module III. The account holds SPY. Module III shortlisted Candidate B, the trend sleeve, and rejected Candidate A as an edge, while leaving one question open: is profitability worth holding as an exposure? You compare six ways of choosing weights, all from skfolio, and check one of them against a textbook solution in cvxpy. You see how far mean–variance weights move when the sample moves. You start from what the account already holds and add Module III's evidence as views in a Black–Litterman model. Last, you run every method out of sample and count the comparison as the search it is.

The question for the account: *is there a better way to split it among SPY, Candidate B and a profitability fund than holding SPY?*

## Objectives

- Compute Euler risk contributions, and check that they sum to the portfolio's volatility.
- Build mean–variance, minimum-variance, risk parity and hierarchical risk parity portfolios with skfolio, and check one against cvxpy.
- Measure how much mean–variance weights move when the sample is resampled.
- Combine an equilibrium prior with views from Module III's posteriors in a Black–Litterman model.
- Compare allocation methods out of sample, log each as a trial, and test the best against holding SPY.

## Before you begin

- Complete Session 18.
- Allow about 2.5 hours.
- skfolio, PyPortfolioOpt and cvxpy were installed with the other libraries in Session 0. If your project predates Module IV, run `pip install -e ".[dev]" -c constraints.txt` again.
- You create `edgelab/allocation.py`.
- The notebook is `notebooks/s19_allocation.py`.

## Three holdings, in excess returns

Every input in this session is a monthly excess return: the return over cash. Cash is then the holding whose excess return is zero, and a portfolio's excess return is the weighted sum of its holdings'. The weights in this session are long only and add up to 1, so the account is fully invested. Session 20 asks how large the whole portfolio should be, with leverage or without.

The three holdings are:

- **SPY**, what the account already owns.
- **Candidate B**, the trend sleeve from Session 8, with its 12-month lookback fixed. Its returns are already in excess of cash. A weight of 20% means that 20% of the account runs the sleeve. Inside it, B holds long and short ETF positions, with a gross exposure that averaged 0.69 times its capital.
- **QUAL**, the iShares MSCI USA Quality Factor ETF. Session 13 rejected profitability as an edge, because QUAL showed no alpha. This session asks the remaining question: does holding it as an exposure change the portfolio's risk?

The sample is February 2016 to December 2025, the months in which B has a full year of history inside the workshop's window. Run Step 1. The output is similar to the following:

```
Months: 2016-02-29 to 2025-12-31 (119)
      mean (annual)  volatility (annual)  Sharpe
SPY          0.1335               0.1505  0.8869
QUAL         0.1236               0.1546  0.7994
B            0.0078               0.0498  0.1560

Correlations
        SPY   QUAL      B
SPY  1.0000 0.9847 0.0606
QUAL 0.9847 1.0000 0.0422
B    0.0606 0.0422 1.0000
```

QUAL's correlation with SPY is 0.98. As an exposure, it nearly duplicates what the account already owns. B is the opposite case: a correlation of 0.06 with SPY, a volatility of 4.98% a year, and a Sharpe ratio of 0.16 over this decade.

Before you run Step 2, write in your journal which of the six methods below you expect to give B the most capital, and why.

## Risk contributions

A portfolio's volatility is σ_p = √(wᵀΣw), where w holds the weights and Σ the covariance matrix. Volatility is homogeneous of degree one in the weights: double every weight and σ_p doubles. Euler's theorem for such functions splits it exactly into one term per holding:

σ_p = Σᵢ wᵢ · ∂σ_p/∂wᵢ = Σᵢ wᵢ (Σw)ᵢ / σ_p

Each term is that holding's **risk contribution**. Divided by σ_p, it is the holding's share of the risk. A holding with a large weight can contribute little risk, and a small weight can contribute much, depending on its volatility and correlations.

Create `edgelab/allocation.py` and start it with the risk contributions and the optimizers:

```python
import numpy as np
import pandas as pd


def risk_contributions(weights, cov):
    w = weights.reindex(cov.index).fillna(0.0)
    sigma = float(np.sqrt(w @ cov @ w))
    return w * (cov @ w) / sigma


def methods():
    from skfolio.optimization import (EqualWeighted, HierarchicalRiskParity, InverseVolatility,
                                      MeanRisk, ObjectiveFunction, RiskBudgeting)

    return {
        "max Sharpe": MeanRisk(objective_function=ObjectiveFunction.MAXIMIZE_RATIO),
        "min variance": MeanRisk(),
        "risk parity": RiskBudgeting(),
        "HRP": HierarchicalRiskParity(),
        "equal weight": EqualWeighted(),
        "inverse volatility": InverseVolatility(),
    }


def fit_weights(returns, models):
    return pd.DataFrame({name: pd.Series(m.fit(returns).weights_, index=returns.columns)
                         for name, m in models.items()}).T
```

`methods` returns fresh optimizers each time it is called, because a fitted skfolio optimizer keeps its weights. Every optimizer is long only and fully invested by default.

Two tests check the arithmetic and the library. `test_risk_contributions_sum_to_total_risk` requires the contributions to add up to √(wᵀΣw). `test_risk_parity_equalizes_contributions` fits skfolio's `RiskBudgeting` to three simulated holdings and requires each to carry a third of the risk, within 0.001.

## Six ways to choose weights

The six methods differ in what they use:

- **Maximum Sharpe ratio**, from Markowitz (1952), uses the means and the covariance matrix. It finds the fully invested portfolio with the highest ratio of mean excess return to volatility, the **tangency portfolio**.
- **Minimum variance** uses only the covariance matrix.
- **Risk parity** gives every holding the same risk contribution. Maillard, Roncalli and Teïletche (2010) studied its properties.
- **Hierarchical risk parity (HRP)**, from López de Prado (2016), first clusters the holdings by correlation. It then splits capital down the tree of clusters by inverse variance. It never inverts the covariance matrix, which makes it less sensitive to estimation error.
- **Equal weight** and **inverse volatility** use no optimizer at all. DeMiguel, Garlappi and Uppal (2009) found that equal weighting was hard for optimized portfolios to beat out of sample.

skfolio provides all six. The plan for this module also listed Riskfolio-Lib, which offers the same methods. This workshop uses skfolio alone, so that one library's conventions cover every method. To fit them and compare their risk, run Step 2. The output is similar to the following:

```
                      SPY   QUAL      B
max Sharpe         0.7398 0.0000 0.2602
min variance       0.0000 0.0837 0.9163
risk parity        0.1615 0.1592 0.6793
HRP                0.0498 0.0472 0.9029
equal weight       0.3333 0.3333 0.3333
inverse volatility 0.2002 0.1949 0.6049

                    volatility (annual)  mean (annual)  risk share SPY  risk share QUAL  risk share B
max Sharpe                       0.1129         0.1008          0.9800           0.0000        0.0200
min variance                     0.0480         0.0175          0.0000           0.0836        0.9164
risk parity                      0.0607         0.0465          0.3333           0.3334        0.3333
HRP                              0.0480         0.0195          0.0566           0.0525        0.8910
equal weight                     0.1035         0.0883          0.4774           0.4888        0.0338
inverse volatility               0.0685         0.0555          0.3952           0.3917        0.2131
```

Read the table by column, then by row.

- **The risk-based methods put most of the capital in B.** B's volatility is a third of SPY's, so equalizing or minimizing risk means holding much more of it. Minimum variance holds 92% in B, and HRP 90%. Their volatility falls to 4.8% a year, and their expected excess return to under 2%. A risk-based method chooses the shape of a portfolio. It says nothing about its size. Holding risk parity at SPY's level of risk would take about 2.5 times leverage, which is Session 20's question.
- **Maximum Sharpe holds 26% in B, and B carries 2% of its risk.** B is nearly uncorrelated with SPY, so each dollar in it adds little to the portfolio's variance. That is what diversification looks like in numbers.
- **QUAL is double-counted by risk parity, and not by HRP.** Risk parity gives SPY and QUAL a third of the risk each, so two-thirds of its risk is one equity bet. HRP clusters SPY and QUAL together first and gives the pair 10% of the capital. Maximum Sharpe drops QUAL entirely.

That answers Session 13's open question. With a correlation of 0.98 to SPY, profitability as held through QUAL adds no diversification to this account. Any weight it gets displaces SPY, and adds QUAL's fees.

## Check the library against the textbook

Before trusting an optimizer, check one answer by hand. The tangency portfolio has a textbook construction: minimize wᵀΣw subject to μᵀw = 1, then rescale the weights to sum to 1. Add it to `edgelab/allocation.py`:

```python
def tangency(mu, cov, long_only=True):
    import cvxpy as cp

    w = cp.Variable(len(mu))
    cons = [mu.to_numpy() @ w == 1] + ([w >= 0] if long_only else [])
    cp.Problem(cp.Minimize(cp.quad_form(w, cov.to_numpy())), cons).solve(solver=cp.CLARABEL)
    x = np.asarray(w.value).ravel()
    return pd.Series(x / x.sum(), index=mu.index)
```

The tests make two checks on simulated data. `test_skfolio_max_sharpe_matches_cvxpy` requires skfolio's maximum-Sharpe weights to match this function's within 0.001. `test_two_asset_minimum_variance_matches_the_closed_form` checks skfolio's minimum variance against the formula for two holdings: w₁ = (σ₂² − σ₁₂)/(σ₁² + σ₂² − 2σ₁₂). To compare skfolio and cvxpy on the real holdings, run Step 3. The output is similar to the following:

```
                    SPY   QUAL      B
skfolio MeanRisk 0.7398 0.0000 0.2602
cvxpy tangency   0.7396 0.0000 0.2604
```

The two solvers agree to 0.0002. The disagreement in the rest of this session comes from the inputs, not the solvers.

## Weights that move with the sample

Mean–variance optimization treats the sample means as exact. They are not. SPY's mean excess return of 13.35% a year comes with a standard error of about 15% / √10, or 4.8 points. Michaud (1989) called mean–variance optimization an error maximizer: it puts the most weight on the holdings whose means are most overestimated.

To see that, refit the tangency portfolio on resampled histories. Each resample draws 119 months at random, with replacement, from the real ones. Add the function to `edgelab/allocation.py`:

```python
def resampled_weights(returns, n=500, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        sample = returns.iloc[rng.integers(0, len(returns), len(returns))]
        rows.append(tangency(sample.mean(), sample.cov()))
    return pd.DataFrame(rows).reset_index(drop=True)
```

Run Step 4. It prints percentiles of each holding's weight across 500 resamples. The output is similar to the following:

```
      0.0500  0.2500  0.5000  0.7500  0.9500
SPY   0.0000  0.3962  0.6225  1.0000  1.0000
QUAL  0.0000  0.0000  0.0000  0.0000  0.5158
B     0.0000  0.0000  0.3116  0.5541  0.7608
```

SPY's weight ranges from 0% to 100% across the middle 90% of resamples. B's ranges from 0% to 76%. Every one of these resamples is a history that could have happened, given the one that did. A weight that moves this much with the sample is not an estimate of anything. It is noise from the means, passed through an optimizer.

## Black–Litterman: start from what you hold

Black and Litterman (1992) proposed a way out. Do not start from sample means. Start from the returns that would make the current portfolio optimal, then move them only as far as your evidence justifies.

The prior is the **equilibrium**: π = δΣw_now, where w_now is what the account holds today, 100% SPY, and δ is a risk aversion. To set δ without using this decade's means, use the market's Sharpe ratio before the window. Over 1963 to 2014, the market earned a Sharpe ratio of 0.39 over cash, so δ = 0.39 / σ_SPY.

The **views** come from Module III's posteriors, not from backtest means:

- **Candidate B.** Session 13's posterior Sharpe ratio for B over cash, after costs, from 2007 to 2025, was 0.3461, with a posterior standard deviation of 0.2093. Times B's volatility, that is an expected excess return of 1.72% a year.
- **QUAL against SPY.** Session 13's posterior information ratio for QUAL was 0.0287, with a standard deviation of 0.2467. Times QUAL's tracking error against SPY, the view is that QUAL beats SPY by almost nothing.

Each view's variance, in the matrix Ω, comes from its posterior standard deviation. A confident view has a small variance and moves the result further. Add a wrapper around PyPortfolioOpt's model to `edgelab/allocation.py`:

```python
def black_litterman(cov, market_weights, risk_aversion, P, Q, omega, tau=0.05):
    from pypfopt import BlackLittermanModel

    pi = risk_aversion * cov @ market_weights.reindex(cov.index).fillna(0.0)
    bl = BlackLittermanModel(cov, pi=pi, P=P, Q=Q, omega=omega, tau=tau)
    return bl.bl_returns(), bl.bl_cov()
```

Each row of P picks out one view. Q holds each view's expected return. skfolio has a Black–Litterman prior too, but it takes each view's confidence as a level between 0 and 1, by Idzorek's method. PyPortfolioOpt accepts Ω directly, and a posterior gives you exactly that: a variance. `test_black_litterman_follows_the_confidence_of_its_view` checks both limits. With a view variance of a million, the result equals the prior. With a variance of 10⁻¹², the view holding's expected return equals the view.

Run Step 5. The output is similar to the following:

```
Market Sharpe ratio, 1963-2014: 0.3915  risk aversion: 2.6009
      prior (annual)  views (annual)  Black-Litterman (annual)  sample (annual)
SPY           0.0589             NaN                    0.0620           0.1335
QUAL          0.0596             NaN                    0.0627           0.1236
B             0.0012          0.0172                    0.0161           0.0078

Tangency weights
                   SPY   QUAL      B
sample means    0.7396 0.0000 0.2604
Black-Litterman 0.1532 0.1359 0.7109
```

Three things changed from the sample.

- **SPY's expected return fell from 13.35% to 6.20% a year.** The sample decade was unusually good for US stocks. The equilibrium, built from 50 earlier years, expects about half as much.
- **B's expected return rose from 0.78% to 1.61%.** The view rests on 2007 to 2025, which includes 2008, so it is stronger than this decade's sample alone.
- **The tangency portfolio now holds 71% in B.** Once SPY is expected to earn its long-run premium rather than its recent one, an uncorrelated 1.6% looks relatively valuable.

Black–Litterman did what it promises: it made the inputs explicit. It also showed how much the answer depends on one number, SPY's expected return. The views use data through 2025, so a walk-forward test of this model would look ahead. It is left out of Step 6.

## Out of sample, and the search it implies

Every weight so far was fitted on the same months it describes. A **walk-forward** test fits each method on 36 months, holds its weights for the next 12, then refits. skfolio's `WalkForward` and `cross_val_predict` do this. Add a function that returns the out-of-sample returns as a pandas Series to `edgelab/allocation.py`:

```python
def walk_forward_returns(model, returns, train=36, test=12):
    from skfolio.model_selection import WalkForward, cross_val_predict

    cv = WalkForward(test_size=test, train_size=train, reduce_test=True)
    pred = cross_val_predict(model, returns, cv=cv)
    return pd.Series(np.asarray(pred.returns), index=pd.DatetimeIndex(pred.observations))
```

`reduce_test=True` keeps the final test window even though it is shorter. Every month after the first training window is then tested. `test_walk_forward_trades_only_after_its_first_training_window` requires the first out-of-sample month to be month 37, and equal weighting to earn the plain average of the holdings.

Choosing among six methods by their out-of-sample results is itself a search. Step 6 logs each method as a trial in the registry from Session 12. The reference lab keeps one registry file per session, so that each notebook's output stays the same when it is rerun. In your project, keep one registry and log everything to it. Run Step 6. The output is similar to the following:

```
Out-of-sample months: 2019-02-28 to 2025-12-31 (83)
                    mean (annual)  volatility (annual)  Sharpe  max drawdown
max Sharpe                 0.1079               0.1265  0.8537       -0.1944
min variance               0.0353               0.0462  0.7653       -0.0657
risk parity                0.0612               0.0648  0.9449       -0.0976
HRP                        0.0380               0.0466  0.8150       -0.0695
equal weight               0.0958               0.1120  0.8550       -0.1643
inverse volatility         0.0691               0.0739  0.9353       -0.1099
hold SPY                   0.1359               0.1652  0.8224       -0.2429

Trials: 28 before this session, 6 here, 34 in all
SPA p-values against holding SPY, at SPY's volatility: {'lower': 0.386, 'consistent': 0.3965, 'upper': 0.3965}
```

Over 83 months out of sample, from February 2019 to December 2025, every method earned a Sharpe ratio between 0.77 and 0.94. Holding SPY earned 0.82. Risk parity ranked first, at 0.94, with less than half of SPY's volatility.

Ranking first among six is not evidence. To compare Sharpe ratios on equal terms, Step 6 scales each method's returns to SPY's volatility, which leaves its Sharpe ratio unchanged. It then runs Hansen's SPA test from Session 12 against holding SPY. The consistent p-value is 0.40. No method beats holding SPY by more than chance would produce among six tries. The registry now holds 34 trials, and the next search starts from that count.

## What this means for the account

- **Profitability stays out as an exposure.** QUAL's correlation with SPY is 0.98, so it adds no diversification.
- **The methods mostly disagree about B's size, not its sign.** Every method that uses B's low correlation gives it some weight. How much depends on the means you believe and on whether you can use leverage.
- **No method beat holding SPY out of sample at equal risk.** Holding SPY remains a valid choice, as the plan says it is.

## Exercises

1. Remove QUAL and rerun Steps 2 and 6. Which methods change most, and why does HRP change least?
2. Give the minimum-variance and maximum-Sharpe optimizers a shrunk covariance matrix: pass `prior_estimator=EmpiricalPrior(covariance_estimator=LedoitWolf())`, from `skfolio.prior` and `skfolio.moments`. Do the weights change?
3. In Step 5, double the standard deviation of B's view. How far does B's Black–Litterman return move toward the prior?
4. Change the walk-forward training window from 36 months to 60. Log the new trials. Does the SPA p-value change?
5. Add TLT to the holdings. How does HRP cluster it, and what happens to B's weight?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 19: risk contributions, optimizers, Black-Litterman and walk-forward allocation"
```

## Check your understanding

1. Why do minimum variance and HRP put about 90% of the capital in Candidate B?

    <details><summary>Answer</summary>

    B's volatility is about a third of SPY's, and its correlation with SPY is near zero. Minimizing or equalizing risk therefore means holding much more of it. The result is a low-risk shape: to reach SPY's level of risk, it would need leverage.

    </details>

1. The tangency portfolio held 74% in SPY on the sample, but anywhere from 0% to 100% across resamples. What does that tell you?

    <details><summary>Answer</summary>

    That the weights are as uncertain as the means that produce them. The optimizer treats estimated means as exact, so sampling error in the means becomes large swings in the weights.

    </details>

1. Risk parity had the best out-of-sample Sharpe ratio, 0.94, against 0.82 for holding SPY. Why not adopt it on that evidence?

    <details><summary>Answer</summary>

    It was the best of six methods tried on 83 months. At equal volatility, the SPA test against holding SPY gave a p-value of 0.40. That difference is what luck alone produces among six tries.

    </details>

## Summary

- Risk contributions split a portfolio's volatility exactly among its holdings. skfolio's risk parity gave each holding a third of the risk.
- Over February 2016 to December 2025, QUAL's correlation with SPY was 0.98. As an exposure, profitability added no diversification.
- Minimum variance and HRP held about 90% in Candidate B, at a volatility of 4.8% a year. Maximum Sharpe held 26% in B, which carried 2% of its risk.
- skfolio and cvxpy agreed on the tangency weights within 0.0002. Across 500 resamples, SPY's tangency weight still ranged from 0% to 100%.
- Black–Litterman, starting from 100% SPY with views from Module III, lowered SPY's expected return from 13.35% to 6.20% a year and raised B's to 1.61%.
- Out of sample over 83 months, the six methods earned Sharpe ratios from 0.77 to 0.94, against 0.82 for holding SPY. The SPA p-value against SPY was 0.40, with 34 trials now logged.

## Next session

In Session 20, you size the portfolio. Kelly's criterion says how much leverage maximizes long-run growth. You measure what estimating the mean costs a Kelly bettor, solve for the Kelly weights of SPY and Candidate B, and check them against the margin rules. Module IV ends with a draft decision memo.
