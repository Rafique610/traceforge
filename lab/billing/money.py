"""Money arithmetic shared by rating, credit and tax."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_cents(amt: Decimal) -> Decimal:
    return amt.quantize(CENT, rounding=ROUND_HALF_UP)


def add_up(amts) -> Decimal:
    return to_cents(sum(amts, ZERO))
