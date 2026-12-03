"""The tier that the whole quantity reaches prices every unit."""

from decimal import Decimal

from billing.plans import Tier
from billing.schemes import scheme


def reached(qty: int, tiers: list[Tier]) -> Tier:
    return next(t for t in tiers if t.up_to is None or qty <= t.up_to)


@scheme("volume")
def price(qty: int, tiers: list[Tier]) -> Decimal:
    return qty * reached(qty, tiers).unit
