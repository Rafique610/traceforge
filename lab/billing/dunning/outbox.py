"""Sends reminders concurrently, retrying with exponential backoff. The lab has no SMTP:
the default sender only logs."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence

from billing.models import Invoice

log = logging.getLogger("billing.dunning")
Sender = Callable[[Invoice], Awaitable[None]]


async def log_sender(inv: Invoice) -> None:
    log.info("reminder: invoice %s of %s %s is late", inv.id, inv.total, inv.currency)


async def _deliver(inv: Invoice, send: Sender, attempts: int, backoff_s: float) -> bool:
    for n in range(attempts):
        try:
            await send(inv)
            return True
        except OSError as e:
            log.warning("reminder for invoice %s failed (try %s): %s", inv.id, n + 1, e)
            if n + 1 < attempts:
                await asyncio.sleep(backoff_s * 2**n)
    return False


async def flush(
    batch: Sequence[Invoice], send: Sender, attempts: int, backoff_s: float
) -> list[bool]:
    return list(
        await asyncio.gather(*(_deliver(i, send, attempts, backoff_s) for i in batch))
    )
