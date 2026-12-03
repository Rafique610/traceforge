"""Turns a plan and the month's quantities into priced lines."""

from collections.abc import Mapping

from billing.models import Line
from billing.money import to_cents
from billing.plans import Plan
from billing.schemes import lookup


def priced_lines(plan: Plan, used: Mapping[str, int]) -> list[Line]:
    out = []
    if plan.base_fee > 0:
        out.append(Line(label="base fee", qty=1, amt=to_cents(plan.base_fee)))
    for ch in plan.charges:
        qty = used.get(ch.meter, 0)
        amt = to_cents(lookup(ch.scheme)(qty, ch.tiers))
        out.append(Line(label=ch.meter, qty=qty, amt=amt))
    return out
