"""Idempotent intake of usage events."""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from billing.models import UsageEvent
from billing.periods import as_utc

log = logging.getLogger("billing.usage")


def record_once(
    session: Session, account_id: int, event_id: str, meter: str, qty: int, at: datetime
) -> bool:
    """Store the event unless this account already sent this id; True when stored."""
    seen = session.scalar(
        select(UsageEvent.id).where(
            UsageEvent.account_id == account_id, UsageEvent.event_id == event_id
        )
    )
    if seen is not None:
        log.info("usage event %s repeated for account %s, ignored", event_id, account_id)
        return False
    session.add(
        UsageEvent(
            account_id=account_id, event_id=event_id, meter=meter, qty=qty, at=as_utc(at)
        )
    )
    session.commit()
    return True
