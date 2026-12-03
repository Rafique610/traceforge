"""Calendar billing months, half-open in UTC."""

import re
from datetime import UTC, datetime
from typing import NamedTuple

_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


class Prd(NamedTuple):
    label: str
    start: datetime
    end: datetime


def month_of(label: str) -> Prd:
    m = _MONTH.match(label)
    if not m:
        raise ValueError(f"period must look like 2026-11, got {label!r}")
    yr, mon = int(m[1]), int(m[2])
    start = datetime(yr, mon, 1, tzinfo=UTC)
    end = datetime(yr + mon // 12, mon % 12 + 1, 1, tzinfo=UTC)
    return Prd(label, start, end)


def as_utc(at: datetime) -> datetime:
    """SQLite drops the zone; everything stored is UTC."""
    return at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)


def falls_in(at: datetime, prd: Prd) -> bool:
    return prd.start <= as_utc(at) < prd.end
