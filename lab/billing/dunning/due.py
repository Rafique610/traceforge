"""Which invoices need a reminder today."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from billing.models import Invoice


def is_late(inv: Invoice, today: date, grace_days: int) -> bool:
    return inv.due_on is not None and today > inv.due_on + timedelta(days=grace_days)


def to_chase(session: Session, today: date, grace_days: int) -> list[Invoice]:
    open_ones = session.scalars(select(Invoice).where(Invoice.status == "issued"))
    return [
        i for i in open_ones if is_late(i, today, grace_days) and i.reminded_on != today
    ]
