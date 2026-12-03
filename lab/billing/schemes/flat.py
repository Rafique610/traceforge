"""Every unit costs the same."""

from decimal import Decimal

from billing.plans import Tier
from billing.schemes import scheme


@scheme("flat")
def price(qty: int, tiers: list[Tier]) -> Decimal:
    return qty * tiers[0].unit
