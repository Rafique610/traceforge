"""Invoice states: draft -> issued -> paid; draft or issued -> cancelled."""

from datetime import date, timedelta

from billing.invoicing.credits import give_back
from billing.models import Account, Invoice

_MOVES = {
    "issue": ({"draft"}, "issued"),
    "pay": ({"issued"}, "paid"),
    "cancel": ({"draft", "issued"}, "cancelled"),
}


class BadState(Exception):
    pass


def advance(inv: Invoice, acct: Account, action: str, today: date, net_days: int) -> None:
    allowed, target = _MOVES[action]
    if inv.status not in allowed:
        raise BadState(f"cannot {action} an invoice that is {inv.status}")
    inv.status = target
    hook = _ON_ENTER.get(target)
    if hook:
        hook(inv, acct, today, net_days)


def _set_due(inv: Invoice, acct: Account, today: date, net_days: int) -> None:
    inv.due_on = today + timedelta(days=net_days)


def _refund(inv: Invoice, acct: Account, today: date, net_days: int) -> None:
    give_back(acct, inv)


_ON_ENTER = {"issued": _set_due, "cancelled": _refund}
