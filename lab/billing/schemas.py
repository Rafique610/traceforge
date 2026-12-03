"""Request and response bodies."""

from datetime import date
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class AccountIn(BaseModel):
    name: str = Field(min_length=1)
    plan: str
    credit: Decimal = Field(default=Decimal("0"), ge=0, decimal_places=2)


class UsageIn(BaseModel):
    event_id: str = Field(min_length=1)
    account_id: int
    meter: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    at: AwareDatetime


class PeriodIn(BaseModel):
    period: str


class LineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    label: str
    qty: int
    amt: Decimal


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    period: str
    status: str
    currency: str
    subtotal: Decimal
    credit: Decimal
    tax: Decimal
    total: Decimal
    due_on: date | None
    lines: list[LineOut]
