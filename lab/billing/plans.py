"""Plan catalogue shapes (filled from the TOML config)."""

from decimal import Decimal

from pydantic import BaseModel, model_validator


class Tier(BaseModel):
    up_to: int | None = None
    unit: Decimal


class Charge(BaseModel):
    meter: str
    scheme: str
    tiers: list[Tier]

    @model_validator(mode="after")
    def _open_top(self):
        bounds = [t.up_to for t in self.tiers]
        if not bounds or bounds[-1] is not None or None in bounds[:-1]:
            raise ValueError("tiers need rising bounds and one open last tier")
        if bounds[:-1] != sorted(bounds[:-1]):
            raise ValueError("tier bounds must rise")
        return self


class Plan(BaseModel):
    base_fee: Decimal = Decimal("0")
    charges: list[Charge] = []
