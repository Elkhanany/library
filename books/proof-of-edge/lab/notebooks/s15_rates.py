# %% [markdown]
# # Session 15: Rates, discounting and the cash sleeve

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F, rates as RT, returns as R, signals as SG
from edgelab import ledger as L, stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: The Treasury curve, 2015 to 2025

# %%
curve = RT.treasury_curve()
print("Days:", len(curve), " maturities (years):", [round(m, 2) for m in curve.columns])
print(curve[[0.25, 2.0, 10.0, 30.0]].resample("YE").last().set_axis(
    ["3 months", "2 years", "10 years", "30 years"], axis=1).set_axis(range(2015, 2026)))
slope = curve[10.0] - curve[0.25]
inverted = slope[slope < 0]
print(f"\n10-year minus 3-month below zero on {len(inverted)} days, "
      f"from {inverted.index[0].date()} to {inverted.index[-1].date()}")
print(f"Deepest inversion: {slope.min():.4f} on {slope.idxmin().date()}")

# %% [markdown]
# ## Step 2: Price, duration and convexity, checked against QuantLib

# %%
import QuantLib as ql

today = ql.Date(15, 2, 2025)
ql.Settings.instance().evaluationDate = today
schedule = ql.Schedule(today, today + ql.Period(10, ql.Years), ql.Period(ql.Semiannual), ql.NullCalendar(),
                       ql.Unadjusted, ql.Unadjusted, ql.DateGeneration.Backward, False)
day_count = ql.Thirty360(ql.Thirty360.BondBasis)
bond = ql.FixedRateBond(0, 100.0, schedule, [0.04], day_count)
y = ql.InterestRate(0.05, day_count, ql.Compounded, ql.Semiannual)
print("A 10-year 4% bond at a 5% yield")
print(pd.DataFrame({
    "edgelab": [RT.bond_price(0.04, 10, 0.05), RT.modified_duration(0.04, 10, 0.05), RT.convexity(0.04, 10, 0.05)],
    "QuantLib": [ql.BondFunctions.cleanPrice(bond, y), ql.BondFunctions.duration(bond, y, ql.Duration.Modified),
                 ql.BondFunctions.convexity(bond, y)],
}, index=["price", "modified duration", "convexity"]).to_string(float_format="{:.10f}".format))

# %% [markdown]
# ## Step 3: Duration and TLT's 2022

# %%
y0 = curve.loc["2021-12-31", [20.0, 30.0]].mean()
y1 = curve.loc["2022-12-30", [20.0, 30.0]].mean()
dy = y1 - y0
D, C = RT.modified_duration(y0, 25, y0), RT.convexity(y0, 25, y0)
tlt = data.load_prices("TLT")["close"]
print(f"Long yield: {y0:.4f} at the end of 2021, {y1:.4f} at the end of 2022, a rise of {dy:.4f}")
print(f"A 25-year par bond: modified duration {D:.2f}, convexity {C:.1f}")
print(pd.Series({
    "duration alone": -D * dy,
    "duration and convexity": -D * dy + 0.5 * C * dy ** 2,
    "exact repricing": RT.bond_price(y0, 25, y1) / 100 - 1,
    "TLT's price, 2022": tlt.loc["2022-12-30"] / tlt.loc["2021-12-31"] - 1,
}, name="price change"))

# %% [markdown]
# ## Step 4: Discount factors from the curve

# %%
rows = {}
for day in ["2021-12-31", "2023-05-04", "2025-02-19"]:
    d = RT.bootstrap_discount_factors(curve.loc[day])
    z = RT.zero_rates(d)
    rows[day] = {"zero, 6 months": z.loc[0.5], "zero, 2 years": z.loc[2.0], "zero, 10 years": z.loc[10.0],
                 "zero, 30 years": z.loc[30.0],
                 "$1 a year for 10 years": d.loc[[float(k) for k in range(1, 11)]].sum()}
table = pd.DataFrame(rows)
table["flat 4.5%"] = [np.nan] * 4 + [sum(1 / 1.045 ** k for k in range(1, 11))]
print(table)
print(f"\n10-year par yield on 2025-02-19: {curve.loc['2025-02-19', 10.0]:.4f}")

# %% [markdown]
# ## Step 5: The cash sleeve

# %%
bills = RT.tbill_returns(RT.load_fred(["DTB3"])["DTB3"])
french_daily = data.load_factors()["rf"]
french_monthly = RT.french_monthly_rf()
yearly = pd.DataFrame({
    "T-bill sleeve": (1 + bills).groupby(bills.index.year).prod() - 1,
    "French, monthly": (1 + french_monthly).groupby(french_monthly.index.year).prod() - 1,
    "French, daily": (1 + french_daily).groupby(french_daily.index.year).prod() - 1,
})
print(yearly)
print("\nCompounded, 2015 to 2025:")
print((1 + yearly).prod() - 1)
print("\nFrench daily rf, values in percent a day:",
      (french_daily * 100).round(4).value_counts().sort_index().to_dict())

# %% [markdown]
# ## Step 6: What cash means for the account

# %%
spy = data.load_prices("SPY")
_, daily = L.buy_and_hold(spy, "SPY")
print(f"Idle cash in the SPY account: mean ${daily['cash'].mean():,.2f}, at most ${daily['cash'].max():,.2f}")
print(f"Interest it would have earned in T-bills: ${RT.interest_on_cash(daily['cash'], bills):,.2f}")
spy_r = R.simple_returns(spy["adj_close"])
print(f"SPY's Sharpe ratio, French daily rf: {S.sharpe(spy_r, french_daily):.4f}"
      f"   T-bill sleeve: {S.sharpe(spy_r, RT.on_days(bills, spy_r.index)):.4f}")

etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, _ = SG.tsmom(etfs, rf=ff_m["rf"])
bills_m = (1 + bills).resample("ME").prod().reindex(trend.index) - 1
sleeve = trend + bills_m
print(f"\nCandidate B, {trend.index[0].date()} to {trend.index[-1].date()}:")
print(pd.Series({"over cash, a year": trend.mean() * 12, "T-bills, a year": bills_m.mean() * 12,
                 "with its capital in T-bills, a year": sleeve.mean() * 12,
                 "growth over cash": (1 + trend).prod() - 1, "growth in T-bills": (1 + bills_m).prod() - 1,
                 "growth with its capital in T-bills": (1 + sleeve).prod() - 1}))
