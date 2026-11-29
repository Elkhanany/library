"""The account ledger: every deposit, trade and dividend, and what the account is worth.

A ledger is the source of truth. Returns, risk and attribution are all computed
from it, never typed in by hand.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Ledger:
    """Cash, share positions and a journal of every entry."""

    cash: float = 0.0
    shares: dict[str, float] = field(default_factory=dict)
    entries: list[dict] = field(default_factory=list)

    def _log(self, date, kind, ticker=None, quantity=0.0, price=0.0,
             amount=0.0, fee=0.0, flow=0.0):
        self.entries.append({
            "date": pd.Timestamp(date), "kind": kind, "ticker": ticker,
            "quantity": quantity, "price": price, "amount": amount,
            "fee": fee, "flow": flow, "cash_after": self.cash,
        })

    def deposit(self, date, amount: float) -> None:
        """Add money from outside the account. This is an external flow."""
        if amount <= 0:
            raise ValueError("A deposit must be positive.")
        self.cash += amount
        self._log(date, "deposit", amount=amount, flow=amount)

    def withdraw(self, date, amount: float) -> None:
        """Take money out of the account. This is a negative external flow."""
        if amount <= 0:
            raise ValueError("A withdrawal must be positive.")
        if amount > self.cash + 1e-9:
            raise ValueError("Not enough cash to withdraw.")
        self.cash -= amount
        self._log(date, "withdraw", amount=-amount, flow=-amount)

    def buy(self, date, ticker: str, quantity: float, price: float,
            fee: float = 0.0) -> None:
        """Buy shares with cash. Raises ValueError if the cash is not there."""
        cost = quantity * price + fee
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        if cost > self.cash + 1e-9:
            raise ValueError(f"Not enough cash: need {cost:,.2f}, have {self.cash:,.2f}.")
        self.cash -= cost
        self.shares[ticker] = self.shares.get(ticker, 0.0) + quantity
        self._log(date, "buy", ticker, quantity, price, -cost, fee)

    def sell(self, date, ticker: str, quantity: float, price: float,
             fee: float = 0.0) -> None:
        """Sell shares for cash. Short selling is not allowed in this ledger."""
        held = self.shares.get(ticker, 0.0)
        if quantity <= 0 or quantity > held + 1e-9:
            raise ValueError(f"Cannot sell {quantity} {ticker}; holding {held}.")
        proceeds = quantity * price - fee
        self.cash += proceeds
        self.shares[ticker] = held - quantity
        self._log(date, "sell", ticker, -quantity, price, proceeds, fee)

    def dividend(self, date, ticker: str, per_share: float) -> float:
        """Credit a cash dividend on the shares held. Returns the amount paid."""
        amount = self.shares.get(ticker, 0.0) * per_share
        if amount > 0:
            self.cash += amount
            self._log(date, "dividend", ticker, self.shares[ticker], per_share, amount)
        return amount

    def market_value(self, prices: dict[str, float]) -> float:
        """Value of all share positions at the given prices."""
        return sum(q * prices[t] for t, q in self.shares.items() if q)

    def equity(self, prices: dict[str, float]) -> float:
        """What the account is worth: cash plus positions."""
        return self.cash + self.market_value(prices)

    def journal(self) -> pd.DataFrame:
        """Every entry, in order, as a table."""
        return pd.DataFrame(self.entries)

    def exposures(self, prices: dict[str, float]) -> pd.DataFrame:
        """The four numbers the workshop keeps apart, one row per line.

        For shares, capital used, notional and market exposure are all the
        market value, and no collateral is posted. Options, added in Session 23,
        are where the four numbers come apart.
        """
        rows = []
        for t, q in self.shares.items():
            if q:
                mv = q * prices[t]
                rows.append({"line": f"{t}, {q:g} shares", "capital": mv,
                             "notional": mv, "collateral": 0.0, "exposure": mv})
        rows.append({"line": "cash", "capital": self.cash, "notional": 0.0,
                     "collateral": 0.0, "exposure": 0.0})
        return pd.DataFrame(rows).set_index("line")


def buy_and_hold(prices: pd.DataFrame, ticker: str, deposit: float = 100_000.0,
                 reinvest: bool = True, fractional: bool = False,
                 fee: float = 0.0,
                 deposits: dict | None = None) -> tuple[Ledger, pd.DataFrame]:
    """Run a buy-and-hold account through a price history, day by day.

    `prices` is the frame from data.load_prices. On the first day the account
    deposits `deposit` and buys at the close. On each ex-dividend date it
    credits the dividend, and, if `reinvest` is true, buys more shares at that
    day's close. With `fractional` false it buys whole shares only, as most
    brokers do for ETFs, and leftover cash stays in the account.

    `deposits` maps later dates to extra amounts, each invested at that
    day's close. A date with no prices raises ValueError instead of being
    skipped. Returns the ledger and a daily table of cash, holdings, equity
    and flow.

    Conventions: dividends are credited on the ex-dividend date, not the
    later payment date, and before any tax.
    """
    extra = {pd.Timestamp(d): a for d, a in (deposits or {}).items()}
    missing = [d.date() for d in extra if d not in prices.index]
    if missing:
        raise ValueError(f"No prices on {missing}: a deposit must fall on a trading day.")
    ledger = Ledger()
    rows = []
    for i, (date, row) in enumerate(prices.iterrows()):
        flow = 0.0
        if i == 0:
            ledger.deposit(date, deposit)
            flow = deposit
            _invest(ledger, date, ticker, row["close"], fractional, fee)
        if row["dividends"] > 0 and i > 0:
            ledger.dividend(date, ticker, row["dividends"])
            if reinvest:
                _invest(ledger, date, ticker, row["close"], fractional, fee)
        if date in extra:
            ledger.deposit(date, extra[date])
            flow += extra[date]
            _invest(ledger, date, ticker, row["close"], fractional, fee)
        holdings = ledger.market_value({ticker: row["close"]})
        rows.append({"date": date, "cash": ledger.cash, "holdings": holdings,
                     "equity": ledger.cash + holdings, "flow": flow})
    return ledger, pd.DataFrame(rows).set_index("date")


def _invest(ledger: Ledger, date, ticker: str, price: float,
            fractional: bool, fee: float) -> None:
    budget = ledger.cash - fee
    quantity = budget / price if fractional else math.floor(budget / price)
    if quantity > 0:
        ledger.buy(date, ticker, quantity, price, fee)
