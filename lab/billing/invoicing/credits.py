"""Prepaid credit: spent on a draft, handed back when it is cancelled."""

from decimal import Decimal

from billing.models import Account, Invoice
from billing.money import ZERO, to_cents


def spend(acct: Account, subtotal: Decimal) -> Decimal:
    used = to_cents(max(min(acct.cr_bal, subtotal), ZERO))
    acct.cr_bal = to_cents(acct.cr_bal - used)
    return used


def give_back(acct: Account, inv: Invoice) -> None:
    acct.cr_bal = to_cents(acct.cr_bal + inv.credit)
