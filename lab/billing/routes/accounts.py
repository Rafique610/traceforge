"""Accounts and usage intake."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from billing.db import get_session
from billing.models import Account
from billing.schemas import AccountIn, UsageIn
from billing.settings import BillingSettings, get_settings
from billing.usage.intake import record_once

router = APIRouter()


def find_account(session: Session, account_id: int) -> Account:
    acct = session.get(Account, account_id)
    if acct is None:
        raise HTTPException(404, "account not found")
    return acct


@router.post("/accounts", status_code=201)
def open_account(
    body: AccountIn,
    session: Session = Depends(get_session),
    cfg: BillingSettings = Depends(get_settings),
):
    if body.plan not in cfg.plans:
        raise HTTPException(422, f"unknown plan {body.plan!r}")
    acct = Account(name=body.name, plan=body.plan, cr_bal=body.credit)
    session.add(acct)
    session.commit()
    return {"id": acct.id, "name": acct.name, "plan": acct.plan, "credit": str(acct.cr_bal)}


@router.post("/usage", status_code=201)
def take_usage(body: UsageIn, response: Response, session: Session = Depends(get_session)):
    find_account(session, body.account_id)
    stored = record_once(
        session, body.account_id, body.event_id, body.meter, body.quantity, body.at
    )
    if not stored:
        response.status_code = 200
    return {"accepted": stored}
