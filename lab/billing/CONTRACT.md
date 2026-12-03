# billing contract

Meters customer usage, turns a calendar month of it into an invoice, and chases late invoices.

## Endpoints

| Endpoint | Input | Output | Edge cases |
|---|---|---|---|
| `POST /accounts` | `{name, plan, credit}` | 201 `{id, name, plan, credit}` | unknown plan -> 422; `credit` defaults to 0, negative -> 422 |
| `POST /usage` | `{event_id, account_id, meter, quantity, at}` | 201 `{accepted: true}` | same `event_id` for the same account again -> 200 `{accepted: false}`, nothing counted twice; `quantity` <= 0 or `at` without a time zone -> 422; unknown account -> 404 |
| `POST /accounts/{id}/invoices` | `{period: "YYYY-MM"}` | 201 draft invoice | a live (not cancelled) invoice for that month exists -> 409; bad period -> 422; unknown account -> 404 |
| `GET /invoices/{id}` | | invoice with lines | missing -> 404 |
| `POST /invoices/{id}/issue` | | status `issued`, `due_on` set | only from `draft`, else 409 |
| `POST /invoices/{id}/pay` | | status `paid` | only from `issued`, else 409 |
| `POST /invoices/{id}/cancel` | | status `cancelled` | from `draft` or `issued`; `paid` -> 409; used credit goes back to the account |
| `POST /dunning/run` | | `{sent, failed}` | no overdue invoice -> zeros |
| `GET /health/live` | | `{status: "ok"}` | |

## Rules

- **Month:** half-open in UTC: `00:00` on the 1st is inside, `00:00` on the next 1st is not. Offsets are converted to UTC first.
- **Money:** two decimals, half up. Each line is rounded on its own; the totals add rounded lines.
- **Schemes:** `flat` = quantity x unit. `graduated` = each tier prices only the units inside it. `volume` = the tier the total reaches prices every unit. A tier's `up_to` is inclusive; the last tier has none.
- **Invoice:** one base-fee line (if the fee is above 0), then one line per plan charge. A charge with no usage appears with quantity 0.
- **Credit:** spent before tax, never more than the subtotal and never below 0 on the account.
- **Tax:** `tax_rate` on (subtotal - credit).
- **Due date:** issue day + `net_days`.
- **Dunning:** an invoice is overdue when today is later than `due_on + grace_days`. At most one reminder per invoice per day. A failing send is tried `reminder_attempts` times in total, waiting `reminder_backoff_s` x 2^n between tries; an invoice whose sends all fail stays eligible.

## Configuration

Highest first: environment `BILLING_<NAME>`, then the TOML file named by `BILLING_CONFIG_FILE` (default `defaults.toml` next to the code), then the field default in `settings.py`. Plans come from the TOML file.

`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` (required), `DB_PASSWORD` (required), `CURRENCY`, `TAX_RATE`, `NET_DAYS`, `GRACE_DAYS`, `REMINDER_ATTEMPTS`, `REMINDER_BACKOFF_S` (all with the `BILLING_` prefix).
