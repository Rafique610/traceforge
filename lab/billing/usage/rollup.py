"""Quantity per meter for one account and one month."""

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from billing.models import UsageEvent
from billing.periods import Prd, falls_in


def per_meter(session: Session, account_id: int, prd: Prd) -> Counter:
    rows = session.scalars(select(UsageEvent).where(UsageEvent.account_id == account_id))
    acc: Counter = Counter()
    for ev in rows:
        if falls_in(ev.at, prd):
            acc[ev.meter] += ev.qty
    return acc
