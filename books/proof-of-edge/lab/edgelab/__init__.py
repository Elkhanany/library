"""edgelab: the research toolkit you build in the Proof of Edge workshop.

Each session adds one module. Each module wraps a standard open-source library
where one exists, and adds only what the library does not provide.

Session 1: data, ledger, returns
Session 2: simulate
Session 3: factors
Session 4: stats
Session 5: fundamentals
Session 6: valuation, events
Session 7: factor_research
Session 8: signals
Session 9: pairs
Session 10: pit (and data.load_many)
Session 11: costs
Session 12: registry
Session 13: validation
Session 14: audit
Session 15: rates
Session 16: positions
Session 17: risk (value at risk and expected shortfall) and stats additions
Session 18: risk (volatility forecasts, covariance and risk models)
Session 19: allocation
Session 20: sizing
"""

__version__ = "0.1.0"

# The workshop's fixed study window. Every number in the session guides comes
# from this window, so your results match the guides.
START = "2015-01-01"
END = "2025-12-31"

# Data from this date on is sealed: held back, unseen, for one final test in
# Session 31. A holdout must be a fixed date, enforced in code.
SEALED_FROM = "2026-01-01"
