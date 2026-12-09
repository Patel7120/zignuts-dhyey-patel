"""Budget status. Pure: no DB, no I/O, no clock. SECURITY-CRITICAL: reviewed line by line.

docs/SPEC.md: pct = used / cap ->
  OK if pct < 0.9 · WARNING if 0.9 <= pct <= 1.0 · OVER if pct > 1.0.
Status compares exact Decimals (never the rounded pct), so exactly 100% is WARNING.
Hours are Decimal only: a float raises TypeError instead of silently losing precision.
"""

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

WARNING_RATIO = Decimal("0.9")
PCT_PLACES = Decimal("0.0001")


class BudgetStatus(StrEnum):
    OK = "OK"
    WARNING = "WARNING"
    OVER = "OVER"


def _check(used: Decimal, cap: Decimal) -> None:
    if not isinstance(used, Decimal) or not isinstance(cap, Decimal):
        raise TypeError("used and cap must be Decimal")
    if cap <= 0:
        raise ValueError("cap must be > 0")


def budget_status(used: Decimal, cap: Decimal) -> BudgetStatus:
    _check(used, cap)
    if used > cap:
        return BudgetStatus.OVER
    if used >= cap * WARNING_RATIO:
        return BudgetStatus.WARNING
    return BudgetStatus.OK


def pct(used: Decimal, cap: Decimal) -> Decimal:
    """used / cap as a ratio (0.92 = 92%), rounded half-up to 4 places."""
    _check(used, cap)
    return (used / cap).quantize(PCT_PLACES, rounding=ROUND_HALF_UP)


def month_bounds(today: dt.date) -> tuple[dt.date, dt.date]:
    """(first day of today's month, first day of the next month): a half-open range."""
    first = today.replace(day=1)
    if first.month == 12:
        return first, dt.date(first.year + 1, 1, 1)
    return first, dt.date(first.year, first.month + 1, 1)
