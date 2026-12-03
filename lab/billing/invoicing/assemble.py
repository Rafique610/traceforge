"""Assembles the draft invoice of one account for one month."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from billing.invoicing.credits import spend
from billing.invoicing.levy import tax_on
from billing.invoicing.lines import priced_lines
from billing.models import Account, Invoice
from billing.money import add_up, to_cents
from billing.periods import Prd
from billing.settings import BillingSettings
from billing.usage.rollup import per_meter

log = logging.getLogger("billing.invoicing")


class AlreadyBilled(Exception):
    pass


def build_draft(
    session: Session, cfg: BillingSettings, acct: Account, prd: Prd
) -> Invoice:
    live = session.scalar(
        select(Invoice.id).where(
            Invoice.account_id == acct.id,
            Invoice.period == prd.label,
            Invoice.status != "cancelled",
        )
    )
    if live is not None:
        raise AlreadyBilled(f"account {acct.id} already has invoice {live} for {prd.label}")
    rows = priced_lines(cfg.plans[acct.plan], per_meter(session, acct.id, prd))
    subtotal = add_up(r.amt for r in rows)
    credit = spend(acct, subtotal)
    tax = tax_on(subtotal - credit, cfg.tax_rate)
    inv = Invoice(
        account_id=acct.id,
        period=prd.label,
        currency=cfg.currency,
        subtotal=subtotal,
        credit=credit,
        tax=tax,
        total=to_cents(subtotal - credit + tax),
        lines=rows,
    )
    session.add(inv)
    session.commit()
    log.info("draft %s for account %s total %s", inv.id, acct.id, inv.total)
    return inv
