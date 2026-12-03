"""billing API entrypoint: `uvicorn billing.main:app`."""

import logging

from fastapi import FastAPI

from billing.routes import accounts, invoices

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
)

app = FastAPI(title="lab billing")
app.include_router(accounts.router)
app.include_router(invoices.router)


@app.get("/health/live")
def live():
    return {"status": "ok"}
