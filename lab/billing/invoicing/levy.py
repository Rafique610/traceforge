"""Tax on what is left after credit."""

from decimal import Decimal

from billing.money import to_cents


def tax_on(net: Decimal, rate: Decimal) -> Decimal:
    return to_cents(net * rate)
