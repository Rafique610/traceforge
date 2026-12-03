"""Each tier prices only the units that fall inside it."""

from decimal import Decimal

from billing.plans import Tier
from billing.schemes import scheme


@scheme("graduated")
def price(qty: int, tiers: list[Tier]) -> Decimal:
    total, floor = Decimal("0"), 0
    for tr in tiers:
        ceil = qty if tr.up_to is None else min(qty, tr.up_to)
        if ceil <= floor:
            break
        total += (ceil - floor) * tr.unit
        floor = ceil
    return total
