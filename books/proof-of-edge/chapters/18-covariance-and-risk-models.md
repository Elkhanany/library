# Session 18: Covariance, GARCH, risk models and attribution

In this session, you model risk as it changes over time and as it spreads across assets. You fit GARCH and GJR-GARCH models to SPY with arch, and test three volatility forecasts against what followed. You estimate the covariance of Candidate B's five ETFs with exponential weighting and with Ledoit–Wolf shrinkage, and check whether their correlations rise in sell-offs. You find the statistical factors in the nine sector ETFs with principal components. Last, you attribute the account's risk to factors, and ask what Candidate B adds once the market and momentum are taken out.

The question for the account: *how risky is the account now, and where does its risk come from?*

## Objectives

- Fit GARCH(1,1) and GJR-GARCH(1,1) models with arch, and read their persistence, half-life and long-run volatility.
- Compare volatility forecasts out of sample, each made with data up to its own date.
- Estimate a covariance matrix with EWMA and with Ledoit–Wolf shrinkage, and test shrinkage out of sample.
- Measure correlations in the tails without being misled by how the days were selected.
- Find statistical factors with principal components, using scikit-learn.
- Split a portfolio's variance into factor and idiosyncratic shares, and orthogonalize a new return stream against existing ones.

## Before you begin

- Complete Session 17.
- Allow about 2.5 hours.
- You add functions to `edgelab/risk.py`.
- The notebook is `notebooks/s18_risk_models.py`.

## Volatility clusters

Session 2 showed that large moves come in clusters. A GARCH model, from Tim Bollerslev (1986), turns that into a forecast. Tomorrow's variance is a weighted mix of a constant, today's squared shock and today's variance:

σ²_(t+1) = ω + α·ε²_t + β·σ²_t

α is how strongly a shock raises tomorrow's variance. β is how much of today's variance carries over. Their sum is the **persistence**. Below 1, variance returns to its long-run level, ω / (1 − α − β), and a shock decays by half in ln(0.5) / ln(α + β) days.

Lawrence Glosten, Ravi Jagannathan and David Runkle (1993) added one term. In **GJR-GARCH**, a negative shock adds γ·ε²_t on top:

σ²_(t+1) = ω + (α + γ·1[ε_t < 0])·ε²_t + β·σ²_t

If γ is positive, falls raise volatility more than rises of the same size. That is the **leverage effect**, and you know it from the option market as skew. Persistence becomes α + β + γ/2, because half of the shocks are negative. Both models here use Student t shocks, which allow fat tails.

## Write the volatility models

Add the fit and its summary to `edgelab/risk.py`. arch fits more reliably on returns in percent, so the function scales them, and ω comes back in percent squared:

```python
def garch_fit(returns, asymmetric=True, dist="t"):
    from arch import arch_model

    am = arch_model(returns.dropna() * 100, mean="Constant", vol="GARCH",
                    p=1, o=1 if asymmetric else 0, q=1, dist=dist)
    return am.fit(disp="off")


def garch_summary(result, periods=252):
    p = result.params
    persistence = p["alpha[1]"] + p["beta[1]"] + p.get("gamma[1]", 0.0) / 2
    long_run = p["omega"] / (1 - persistence) if persistence < 1 else np.inf
    return {"persistence": float(persistence),
            "half-life of a shock (days)": float(np.log(0.5) / np.log(persistence)),
            "long-run vol (annual)": float(np.sqrt(long_run * periods) / 100)}
```

Read `test_garch_recovers_a_simulated_model`. It uses arch to simulate 8,000 days from a model whose answer is known: ω = 0.05, α = 0.10 and β = 0.85. The persistence is 0.95, and the long-run variance is 1 percent squared, a daily volatility of 1%. The fit must find a persistence below 1, within 0.03 of 0.95, and a long-run volatility within 15% of the sample's. A model that fails on data it generated cannot be trusted on SPY.

Before you run Step 1, write in your journal whether you expect a 1% fall to raise SPY's volatility more than a 1% rise, and by how much.

Run Step 1. The output is similar to the following:

```
GARCH(1,1)
          estimate  t-statistic
mu          0.1017       8.3630
omega       0.0222       3.7100
alpha[1]    0.1743       7.5678
beta[1]     0.8203      39.0065
nu          5.5547       9.5016
persistence                        0.9945
half-life of a shock (days)      126.4182
long-run vol (annual)              0.3201
log-likelihood                -3,463.2634
dtype: float64

GJR-GARCH(1,1)
          estimate  t-statistic
mu          0.0746       6.1482
omega       0.0261       4.6351
alpha[1]    0.0056       0.3986
gamma[1]    0.2825       6.4253
beta[1]     0.8337      39.2267
nu          5.8709       8.7511
persistence                        0.9806
half-life of a shock (days)       35.3163
long-run vol (annual)              0.1839
log-likelihood                -3,416.2961
dtype: float64

Sample volatility (annual): 0.1779
```

The plain GARCH model has a persistence of 0.9945. A shock takes 126 days to halve, and the implied long-run volatility is 32.01% a year, against a sample volatility of 17.79%. Close to a persistence of 1, the long-run level is poorly pinned down: a small error in α + β moves it a lot.

The GJR model tells a different story. α is 0.0056, with a t-statistic of 0.40: a rise barely raises volatility at all. γ is 0.2825, with a t-statistic of 6.43: almost all of SPY's volatility response comes from falls. With that asymmetry allowed for, persistence drops to 0.9806, a shock halves in 35 days, and the long-run volatility, 18.39%, is close to the sample's. The log-likelihood improves by 47 points for one extra parameter. A likelihood-ratio test would need only 1.92 points to reject the simpler model at 5%.

The degrees of freedom of the t distribution, ν, are about 5.6 and 5.9. Even after volatility is modeled, SPY's shocks have fat tails. That is why Session 17's filtered simulation used the empirical shocks rather than normal ones.

## Which forecast of next month is best?

A model's fit is not a forecast. To test forecasts, make them as you would have: at each month end, with data up to that day only, forecast the volatility of the next 21 trading days. Then compare with what happened.

Add the comparison to `edgelab/risk.py`. It compares three forecasters. The first is GJR-GARCH, refitted at each month end. The second is EWMA with λ = 0.94, the RiskMetrics choice. The third is the trailing year's standard deviation:

```python
def monthly_vol_forecasts(returns, min_obs=500, horizon=21, periods=252):
    from arch import arch_model

    r = returns.dropna()
    am = arch_model(r * 100, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t")
    month_ends = r.groupby(r.index.to_period("M")).tail(1).index
    rows = {}
    for day in month_ends:
        i = r.index.get_loc(day)
        if i < min_obs or i + horizon >= len(r):
            continue
        res = am.fit(last_obs=r.index[i + 1], disp="off")
        fc = res.forecast(horizon=horizon, start=day, reindex=False)
        rows[day] = {
            "GJR-GARCH": np.sqrt(fc.variance.iloc[0].mean() * periods) / 100,
            "EWMA": np.sqrt((r.iloc[: i + 1] ** 2).ewm(alpha=0.06).mean().iloc[-1] * periods),
            "trailing year": r.iloc[i - 251: i + 1].std() * np.sqrt(periods),
            "realized": np.sqrt((r.iloc[i + 1: i + 1 + horizon] ** 2).mean() * periods),
        }
    return pd.DataFrame(rows).T
```

As in Session 17, `last_obs` is exclusive. The fit with `last_obs=r.index[i + 1]` uses returns up to the month end, day i, and nothing after it. The GARCH forecast for the month is the average of its 21 daily variance forecasts. The EWMA's smoothing weight, 0.06, is 1 − λ.

Run Step 2. The output is similar to the following:

```
Forecasts made at 108 month ends, from 2016-12-30 to 2025-11-28
               mean absolute error  root mean squared error  correlation with realized
GJR-GARCH                   0.0543                   0.0797                     0.6654
EWMA                        0.0558                   0.1010                     0.4895
trailing year               0.0756                   0.1171                     0.1690
```

Over 108 months, GJR-GARCH was the best forecaster. Its root mean squared error was 7.97 points of annual volatility, and its forecasts had a correlation of 0.67 with what followed. EWMA came close on mean absolute error, 5.58 points against 5.43, but missed more badly in the months that mattered. The trailing year was the worst: its correlation with next month's volatility was 0.17.

That last line concerns Candidate B. B scales each ETF by its trailing year's volatility, the weakest of the three forecasts. Session 16's volatility targeting uses an EWMA instead. A better forecast is a change to B, so if you try it, log it in your registry as a new trial.

## The covariance of five ETFs

One asset needs a variance. A portfolio needs a covariance matrix: every asset's variance, and every pair's covariance. Two estimates improve on the plain sample covariance.

- **EWMA covariance** applies RiskMetrics' recursion to the whole matrix: Σ_t = λ·Σ_(t−1) + (1 − λ)·r_t·r_tᵀ, with λ = 0.94. Recent days count most, so the estimate describes the current market.
- **Ledoit–Wolf shrinkage** (Olivier Ledoit and Michael Wolf, 2004) pulls the sample covariance S toward a simple target F, a scaled identity matrix: Σ̂ = δ·F + (1 − δ)·S. The weight δ is chosen from the data to minimize the expected error. With many observations per asset, δ is small. With few, it is large, because the sample covariance is then mostly noise.

Add both to `edgelab/risk.py`. scikit-learn computes the shrinkage:

```python
def ewma_cov(returns, lam=0.94):
    r = returns.dropna().to_numpy()
    sigma = np.cov(r[:20], rowvar=False)
    for row in r[20:]:
        sigma = lam * sigma + (1 - lam) * np.outer(row, row)
    return pd.DataFrame(sigma, index=returns.columns, columns=returns.columns)


def shrunk_cov(returns):
    from sklearn.covariance import LedoitWolf

    lw = LedoitWolf().fit(returns.dropna().to_numpy())
    return pd.DataFrame(lw.covariance_, index=returns.columns, columns=returns.columns), float(lw.shrinkage_)
```

Two tests check them. `test_ewma_covariance_tracks_a_constant_covariance` feeds the EWMA 20,000 days with a known, constant covariance. The EWMA must find that covariance. `test_shrinkage_beats_the_sample_covariance_with_few_observations` draws 30 days for 20 assets, fewer than two observations per asset, 30 times. The shrunk estimate's average error must be below 80% of the sample covariance's.

Run Step 3. The output is similar to the following:

```
Sample correlation, 2015 to 2025
        SPY     EFA     TLT    GLD     DBC
SPY  1.0000  0.8484 -0.1850 0.0442  0.3495
EFA  0.8484  1.0000 -0.1588 0.1396  0.3833
TLT -0.1850 -0.1588  1.0000 0.2810 -0.1669
GLD  0.0442  0.1396  0.2810 1.0000  0.2595
DBC  0.3495  0.3833 -0.1669 0.2595  1.0000

EWMA correlation on 2025-12-31
       SPY    EFA     TLT     GLD     DBC
SPY 1.0000 0.8224  0.2726  0.2614  0.3773
EFA 0.8224 1.0000  0.2086  0.2873  0.2980
TLT 0.2726 0.2086  1.0000 -0.1784 -0.0477
GLD 0.2614 0.2873 -0.1784  1.0000  0.5390
DBC 0.3773 0.2980 -0.0477  0.5390  1.0000

Annual volatility
                SPY    EFA    TLT    GLD    DBC
sample       0.1779 0.1721 0.1504 0.1475 0.1762
EWMA, latest 0.1043 0.0960 0.0765 0.2243 0.1300
Ledoit–Wolf shrinkage on 2,765 days: 0.0183
```

Over the whole decade, long Treasuries were a hedge: TLT's correlation with SPY was −0.185. At the end of 2025, the EWMA put it at +0.273. Stocks and bonds were moving together. Gold's volatility, 14.75% over the decade, was 22.43% at the end of 2025, while the volatility of stocks and bonds was below its average.

A covariance matrix is a statement about a period. The sample matrix describes 2015 to 2025 on average. The EWMA describes the last few months. A portfolio built today on the decade's average would count on a bond hedge that was not working at the time.

With 2,765 days for five assets, Ledoit–Wolf shrinks by only 1.83%. With that much data, the sample covariance needs little help.

## Do correlations rise in sell-offs?

Practitioners often say that correlations go to one in a crash. Testing that claim has a trap. Kristin Forbes and Roberto Rigobon (2002) showed that selecting days by the size of a move changes the measured correlation, even when the true correlation never changes.

`test_tail_correlations_are_biased_even_when_the_truth_is_constant` shows the trap. It draws 200,000 days from two normal series with a constant correlation of 0.5. On the 10% of days when the first series fell most, the measured correlation is below 0.3. On the 10% when it rose most, it is also below 0.3, and within 0.03 of the first figure. Selecting a tail lowers the measured correlation, and it lowers it by the same amount in both tails. So compare the worst days with the best days, not with all days.

Add the comparison to `edgelab/risk.py`:

```python
def conditional_correlations(returns, on, share=0.1):
    r = returns.dropna()
    low, high = r[on].quantile(share), r[on].quantile(1 - share)
    groups = {"worst days": r[r[on] <= low], "best days": r[r[on] >= high], "all days": r}
    return pd.DataFrame({name: g.corr()[on].drop(on) for name, g in groups.items()})
```

Run Step 4. The output is similar to the following:

```
Correlation with SPY on SPY's worst and best 10% of days
     worst days  best days  all days
EFA      0.8132     0.7312    0.8484
TLT     -0.1768    -0.1931   -0.1850
GLD      0.1452     0.1635    0.0442
DBC      0.4576     0.1216    0.3495
```

The commodity ETF is the asymmetric one. Its correlation with SPY was 0.46 on SPY's worst days and 0.12 on its best: commodities fell with stocks, but did not rise with them. International stocks were also more correlated on the way down, 0.81 against 0.73. Treasuries and gold behaved the same in both tails.

For Candidate B, this matters more than the average correlation. Its diversification in a sell-off comes from TLT and GLD. DBC adds to the losses exactly when it is long and stocks are falling.

## Shrinkage when observations are few

Step 3 had plenty of data. A risk model estimated on a short window, such as 60 days, does not. Run Step 5. It estimates the nine sector ETFs' covariance on 45 consecutive windows of 60 days, and compares each estimate with the covariance of the following 60 days. The output is similar to the following:

```
45 windows of 60 days, nine sector ETFs; error against the next 60 days' covariance
sample        1.0000
Ledoit–Wolf   0.9552
Name: mean error, relative to the sample covariance, dtype: float64
Windows where Ledoit–Wolf was closer: 0.5333
Mean shrinkage: 0.1274
```

With about seven observations per asset, Ledoit–Wolf shrank by 12.74% on average. Its error against the next 60 days was 4.48% lower than the sample covariance's, and it was closer in 53.33% of windows. That is a small gain, because most of the error here is not estimation noise. The covariance of the next 60 days is itself noisy, and it differs from the last 60 because markets change. Shrinkage cures the first problem, not the second.

## Statistical factors

Session 3's factors were defined by economists: market, size, value, profitability, investment and momentum. Principal components find factors in the data instead. The first component is the combination of assets with the most variance. Each later one has the most variance left, uncorrelated with those before it.

Add the decomposition to `edgelab/risk.py`. scikit-learn does the work:

```python
def principal_components(returns):
    from sklearn.decomposition import PCA

    pca = PCA().fit(returns.dropna().to_numpy())
    names = [f"PC{i + 1}" for i in range(pca.n_components_)]
    return (pd.Series(pca.explained_variance_ratio_, index=names),
            pd.DataFrame(pca.components_.T, index=returns.columns, columns=names))
```

`test_principal_components_reproduce_the_covariance` checks the defining property: the loadings and each component's variance rebuild the sample covariance exactly. Nothing is lost by rotating to components. It is only reorganized.

Run Step 6. The output is similar to the following:

```
PC1   0.6773
PC2   0.1198
PC3   0.0752
PC4   0.0375
Name: share of variance, dtype: float64
       PC1     PC2     PC3
XLB 0.3578  0.0120  0.0099
XLE 0.4368  0.8149 -0.0356
XLF 0.3794  0.0434 -0.0217
XLI 0.3512 -0.0258 -0.0111
XLK 0.3745 -0.3940 -0.3937
XLP 0.2002 -0.1615  0.3601
XLU 0.2202 -0.1737  0.7634
XLV 0.2514 -0.1787  0.1700
XLY 0.3492 -0.2996 -0.3189
```

Three components explain 87.23% of the sectors' daily variance. The first, 67.73%, loads positively on every sector: it is the market. The second, 11.98%, is energy against technology and consumer discretionary. The third, 7.52%, is utilities and staples against technology and discretionary: defensive against growth. The sign of each component is arbitrary; what it contrasts is not.

## Where the risk comes from

A factor regression from Session 3 also splits variance. With factor exposures β, factor covariance Σ_f and residual variance σ²_ε, the variance of a portfolio's return is

Var(r) = βᵀ·Σ_f·β + σ²_ε

Factor k's share is β_k·(Σ_f·β)_k divided by Var(r). The shares add up to 1, with the idiosyncratic share σ²_ε / Var(r). A share can be negative: a factor whose exposure offsets the others reduces risk.

Add the split to `edgelab/risk.py`:

```python
def factor_risk_shares(results):
    X = pd.DataFrame(results.model.exog, columns=results.model.exog_names).drop(columns="const")
    beta = results.params.drop("const")
    cov = X.cov()
    total = np.var(results.model.endog, ddof=1)
    shares = beta * (cov @ beta) / total
    shares["idiosyncratic"] = np.var(results.resid, ddof=1) / total
    return shares
```

`test_factor_risk_shares_add_up_to_one` regresses a simulated return on two factors and requires the shares to sum to exactly 1. That holds because an ordinary regression with an intercept splits the sample variance into a fitted part and a residual part, with nothing left over.

Run Step 7. It attributes three monthly return streams to the five factors and momentum: SPY's excess return, Candidate B and the account with B added at full size. B's returns are already in excess of cash, so the regressions use `zero_cost=True`. The output is similar to the following:

```
Share of monthly variance, 2016 to 2025, five factors and momentum
                  SPY       B  SPY plus B
mkt_rf         1.0141  0.0110      0.9689
smb           -0.0192 -0.0004     -0.0151
hml            0.0005 -0.0006      0.0020
rmw            0.0034  0.0096      0.0005
cma           -0.0024  0.0001      0.0002
mom            0.0001  0.1521     -0.0484
idiosyncratic  0.0035  0.8282      0.0919
SPY          0.1505
B            0.0498
SPY plus B   0.1614
Name: annual volatility, dtype: float64
```

SPY's risk is the market's: 101.41% of its variance, offset by −1.92% from size, because SPY holds large companies. B's risk is mostly its own, 82.82%, with 15.21% from momentum. Added to the account at full size, B raises its volatility from 15.05% to 16.14%. The market still carries 96.89% of the combined variance. B is too small and too uncorrelated to change what the account's risk is.

## What does B add?

A new return stream is worth adding only for the part that existing ones do not already supply. To isolate it, regress the new stream on the existing ones, and keep the intercept and the residual. That is **orthogonalization**.

Add it to `edgelab/risk.py`:

```python
def orthogonalize(returns, existing):
    import statsmodels.api as sm

    df = existing.join(returns.rename("y"), how="inner").dropna()
    fit = sm.OLS(df["y"], sm.add_constant(df.drop(columns="y"))).fit()
    return (fit.params["const"] + fit.resid).rename(f"{returns.name} orthogonalized")
```

`test_orthogonalized_returns_are_uncorrelated_with_what_explained_them` checks that the output has zero correlation with every series it was orthogonalized against.

Run Step 8. It orthogonalizes B against SPY's excess return and the momentum factor. The output is similar to the following:

```
                estimate  t_stat  ci_low  ci_high
alpha (annual)   -0.0044 -0.2839 -0.0347   0.0259
SPY               0.0848  1.9205 -0.0017   0.1713
momentum          0.1568  4.8053  0.0929   0.2208
B's Sharpe ratio                    0.1560
Sharpe ratio of B orthogonalized   -0.0958
correlation of B with momentum      0.3155
dtype: float64
```

From 2016 to 2025, B's small return is explained by its exposures. It loaded 0.157 on the momentum factor, with a t-statistic of 4.81, and 0.085 on SPY. Its alpha over both was −0.44% a year, with a t-statistic of −0.28. Orthogonalized, its Sharpe ratio falls from 0.16 to −0.10.

This does not overturn Session 13. That verdict rested on 2007 to 2025, and most of its evidence came from 2008, which this window does not contain. It does say what B is in calm years: a mild exposure to momentum and the market, plus a hedge that pays in long crises. The momentum factor itself is a long–short portfolio of stocks, costly to trade, so B is not a cheaper way to own it.

## What this means for the account

- **Use GJR-GARCH or EWMA for current volatility.** The trailing year was the worst forecast of next month's volatility, with a correlation of 0.17 against 0.67 for GJR-GARCH.
- **Use a recent covariance, and know which one.** At the end of 2025, the stock–bond correlation was +0.27, not the decade's −0.19.
- **Expect the commodity sleeve to hurt in a sell-off.** DBC's correlation with SPY was 0.46 on SPY's worst days and 0.12 on its best.
- **Add B for its crisis behavior, not its average.** In the design window, its return was explained by momentum and the market. Session 19 decides how much of it to hold.

## Exercises

1. Fit GJR-GARCH to TLT and to GLD. Does either show a leverage effect, a positive γ? For which asset would you expect the opposite sign, and why?
2. Add a fourth forecaster to Step 2: plain GARCH(1,1). Does ignoring the asymmetry cost accuracy out of sample?
3. Rerun Step 5 with windows of 20 days and of 250 days. How do the mean shrinkage and the gain over the sample covariance change?
4. Repeat Step 4 with a share of 5% instead of 10%. Does DBC's asymmetry grow or shrink in the more extreme tails?
5. Before you run it, predict B's alpha over SPY and momentum on 2007 to 2025, using the long history from Session 13. Then run it.

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 18: GARCH forecasts, covariance estimates, tail correlations, PCA and risk attribution"
```

## Check your understanding

1. A GARCH(1,1) fit has a persistence of 0.9945 and a GJR fit 0.9806. What does the difference mean in days, and why does it matter for a long-run volatility forecast?

    <details><summary>Answer</summary>

    A shock halves in ln(0.5) / ln(persistence) days: 126 days for GARCH and 35 for GJR. Close to 1, small changes in persistence move the long-run variance, ω / (1 − persistence), a great deal. Plain GARCH implied a long-run volatility of 32%, against 18% for GJR and 17.8% in the sample.

    </details>

1. On SPY's worst 10% of days, an asset's correlation with SPY is 0.30, against 0.50 on all days. Has the asset become a better hedge in sell-offs?

    <details><summary>Answer</summary>

    Not necessarily. Selecting days by the size of a move lowers the measured correlation even when the true one is constant. Compare the worst days with the best days instead. If they show the same correlation, the tail behaves like the rest. DBC's 0.46 on the worst days against 0.12 on the best shows a real asymmetry.

    </details>

1. B's Sharpe ratio was 0.16 over 2016 to 2025, and −0.10 after orthogonalizing against SPY and momentum. Should B be dropped?

    <details><summary>Answer</summary>

    Not on this evidence alone. The window excludes 2008, where most of B's evidence came from, and Session 13's rule judged it on 2007 to 2025. The result does say that in calm years B's return comes from exposures, so the case for holding it rests on its crisis behavior.

    </details>

## Summary

- On SPY, GJR-GARCH found almost all of the volatility response in falls: γ was 0.28, with a t-statistic of 6.43, and α was 0.006. Its persistence was 0.981, a 35-day half-life, and its long-run volatility of 18.39% matched the sample's 17.79%. Plain GARCH implied 32.01%.
- Over 108 months, GJR-GARCH forecast next month's volatility best: a root mean squared error of 7.97 points and a correlation of 0.67 with the outcome. The trailing year's correlation was 0.17.
- The stock–bond correlation was −0.19 over 2015 to 2025 and +0.27 by EWMA at the end of 2025.
- DBC's correlation with SPY was 0.46 on SPY's worst 10% of days and 0.12 on its best. TLT's was −0.18 and −0.19.
- On 60-day windows of nine sector ETFs, Ledoit–Wolf shrank by 12.74% and reduced the error against the next 60 days by 4.48%.
- Three principal components explained 87.23% of sector variance: the market, energy against technology, and defensive against growth.
- B's variance was 82.82% its own and 15.21% momentum. Orthogonalized against SPY and momentum, its 2016 to 2025 Sharpe ratio fell from 0.16 to −0.10, with an alpha of −0.44% a year.

## Next session

In Session 19, you build the account's first combined portfolio. You allocate between SPY, Candidate B and QUAL, the quality fund held as an exposure, with the rest in cash. You do it by mean–variance optimization, Black–Litterman, risk parity and hierarchical risk parity, and compare their risk contributions out of sample.
