"""One dunning pass: pick the late invoices, send, mark the ones that went out."""

from datetime import date

from sqlalchemy.orm import Session

from billing.dunning.due import to_chase
from billing.dunning.outbox import Sender, flush
from billing.settings import BillingSettings


async def chase(
    session: Session, cfg: BillingSettings, today: date, send: Sender
) -> tuple[int, int]:
    batch = to_chase(session, today, cfg.grace_days)
    results = await flush(batch, send, cfg.reminder_attempts, cfg.reminder_backoff_s)
    for inv, ok in zip(batch, results, strict=True):
        if ok:
            inv.reminded_on = today
    session.commit()
    return sum(results), len(results) - sum(results)
