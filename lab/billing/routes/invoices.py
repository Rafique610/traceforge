"""Invoices and the dunning trigger."""

from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from billing.clock import utc_now
from billing.db import get_session
from billing.dunning.outbox import Sender, log_sender
from billing.dunning.run import chase
from billing.invoicing.assemble import AlreadyBilled, build_draft
from billing.invoicing.lifecycle import BadState, advance
from billing.models import Account, Invoice
from billing.periods import month_of
from billing.routes.accounts import find_account
from billing.schemas import InvoiceOut, PeriodIn
from billing.settings import BillingSettings, get_settings

router = APIRouter()


def get_clock() -> Callable[[], datetime]:
    return utc_now


def get_sender() -> Sender:
    return log_sender


def _find(session: Session, invoice_id: int) -> Invoice:
    inv = session.get(Invoice, invoice_id)
    if inv is None:
        raise HTTPException(404, "invoice not found")
    return inv


@router.post("/accounts/{account_id}/invoices", status_code=201, response_model=InvoiceOut)
def draft_invoice(
    account_id: int,
    body: PeriodIn,
    session: Session = Depends(get_session),
    cfg: BillingSettings = Depends(get_settings),
):
    acct = find_account(session, account_id)
    try:
        return build_draft(session, cfg, acct, month_of(body.period))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except AlreadyBilled as e:
        raise HTTPException(409, str(e)) from e


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def show_invoice(invoice_id: int, session: Session = Depends(get_session)):
    return _find(session, invoice_id)


def _move(action: str):
    def handler(
        invoice_id: int,
        session: Session = Depends(get_session),
        cfg: BillingSettings = Depends(get_settings),
        clock: Callable[[], datetime] = Depends(get_clock),
    ):
        inv = _find(session, invoice_id)
        acct = session.get(Account, inv.account_id)
        try:
            advance(inv, acct, action, clock().date(), cfg.net_days)
        except BadState as e:
            raise HTTPException(409, str(e)) from e
        session.commit()
        return inv

    return handler


for _action in ("issue", "pay", "cancel"):
    router.add_api_route(
        f"/invoices/{{invoice_id}}/{_action}",
        _move(_action),
        methods=["POST"],
        response_model=InvoiceOut,
        name=f"{_action}_invoice",
    )


@router.post("/dunning/run")
async def run_dunning(
    session: Session = Depends(get_session),
    cfg: BillingSettings = Depends(get_settings),
    clock: Callable[[], datetime] = Depends(get_clock),
    send: Sender = Depends(get_sender),
):
    sent, failed = await chase(session, cfg, clock().date(), send)
    return {"sent": sent, "failed": failed}
