"""TF-A4-v1.1 additions (built by Claude, claude-opus-5-5, 4 Dec 2026, at the owner's request).

Each spec becomes datasets/cases/<id>/ (case.json, mutation.patch, meta.json), a reproducer and, for
fault cases, hidden tests. `edits` are exact (path, old, new) replacements on the pristine lab; the
patch is their unified diff. Built by scripts/tfa4_v11_build.py, then checked with `task case:verify`.
"""

SHOP_REPRO = "tfa4-001"  # conftest templates copied from existing cases (same fixtures)
WORKER_REPRO = "tfa4-005"
BILLING_REPRO = "tfa4-061"

COMMON = {"split": "test", "builder": "claude", "build_assistant": "claude-opus-5-5"}
PROV = "injected by mutation.patch; written by Claude (claude-opus-5-5) for TF-A4-v1.1 at Ruhan's request"
PROV_CTRL = "nothing injected (control); written by Claude (claude-opus-5-5) for TF-A4-v1.1 at Ruhan's request"

FAULTS = [
    # ---------------------------------------------------------------- worker: shared retry helper
    dict(
        case_id="tfa4-133", service="worker", cause_class="application_code",
        fault_family="retry_gives_up_silently",
        edits=[
            ("lab/worker/retry.py",
             "    Total calls = retries + 1. The last exception propagates.\n",
             "    Total calls = retries + 1. When every call fails, None is returned and the caller decides.\n"),
            ("lab/worker/retry.py",
             "            if attempt == retries:\n                raise\n",
             "            if attempt == retries:\n                return None\n"),
        ],
        gold_symbols=[("lab/worker/retry.py", "with_backoff")],
        faults=[("final failure swallowed and None returned instead of re-raising the last error",
                 "application_code", "lab/worker/retry.py", "with_backoff")],
        distance=2,
        incident_text="Some orders never get confirmed and nobody is told: they stay pending, and the list operations staff review for orders the worker could not handle stays empty.",
        logs="INFO worker.main worker consuming orders:confirm on lab_redis:6379",
        steps=["Queue a confirmation for an order whose database writes keep failing", "Let the worker drain the queue", "Look at the failure list"],
        dependency_path=["worker.main", "consume_once", "with_backoff"],
        causal_explanation="The shared retry helper returns None after the last failed try instead of raising, so the job loop believes the job succeeded and never parks it; start-up connection checks are affected the same way. The helper's docstring was changed to describe the wrong behaviour as intended.",
        expected_diagnosis="application_code: the shared retry helper swallows the final failure",
        expected_repair="re-raise on the last attempt (and restore the docstring)",
        tags=["shared_utility", "misleading_comment", "indirect_dependency", "vocabulary_mismatch", "generic_error"],
        difficulty="hard",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_an_order_that_cannot_be_saved_ends_in_the_failure_list(rig):
    rig.order(41)
    rig.send(41, "9.50")
    rig.run(failing_commits=10)
    assert rig.status(41) == "pending"
    assert len(rig.listed("orders:confirm:dead")) == 1
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"

import pytest
from worker.retry import with_backoff


def test_the_last_error_reaches_the_caller():
    def boom():
        raise OSError("still down")

    with pytest.raises(OSError):
        with_backoff(boom, retries=2, base=0, sleep=lambda s: None)


def test_a_late_success_is_returned():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise OSError("not yet")
        return "done"

    assert with_backoff(flaky, retries=3, base=0, sleep=lambda s: None) == "done"
""",
    ),
    # ---------------------------------------------------------------- shop_api: shared cent helper
    dict(
        case_id="tfa4-134", service="shop_api", cause_class="application_code",
        fault_family="cent_helper_truncates",
        edits=[("lab/shop_api/app/pricing.py",
                "from decimal import ROUND_HALF_UP, Decimal\n",
                "from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal\n"),
               ("lab/shop_api/app/pricing.py",
                "    return value.quantize(CENT, rounding=ROUND_HALF_UP)\n",
                "    return value.quantize(CENT, rounding=ROUND_DOWN)\n")],
        gold_symbols=[("lab/shop_api/app/pricing.py", "money")],
        faults=[("shop's shared amount helper drops fractions of a cent instead of rounding half up",
                 "application_code", "lab/shop_api/app/pricing.py", "money")],
        distance=2,
        incident_text="Accounting finds the sales tax on many quotes is one cent below what their spreadsheet gives for the same goods amount. It is never above, only below or equal.",
        logs="",
        steps=["Add a product priced 10.05", "Order one piece", "Ask for the quote and compare the tax with 17% of the goods amount"],
        dependency_path=["GET /orders/{id}/quote", "quote", "tax_amount", "money"],
        causal_explanation="The shop's shared amount helper truncates to the cent; every caller (tax, discount, totals) loses the half-cent round-up. Its docstring still says half up.",
        expected_diagnosis="application_code: the shared cent helper truncates instead of rounding half up",
        expected_repair="quantize with ROUND_HALF_UP",
        tags=["shared_utility", "misleading_comment", "vocabulary_mismatch", "indirect_dependency"],
        difficulty="hard",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_tax_on_ten_oh_five_rounds_up(shop):
    order = shop.order(shop.product("10.05"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["tax"] == "1.71"
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"

from decimal import Decimal

from app.pricing import line_total, money


def test_half_a_cent_goes_up():
    assert money(Decimal("2.345")) == Decimal("2.35")


def test_a_line_of_thirds_rounds_to_the_nearest_cent():
    assert line_total(Decimal("0.335"), 3) == Decimal("1.01")
""",
    ),
    # ---------------------------------------------------------------- shop_api: two-file contract
    dict(
        case_id="tfa4-135", service="shop_api", cause_class="application_code",
        fault_family="coupon_signature_drift",
        edits=[("lab/shop_api/app/coupons.py",
                "def discount_pct(code: str, codes: dict[str, int], cap: int, expires: date, today: date) -> int:\n",
                "def discount_pct(code: str, codes: dict[str, int], expires: date, cap: int, today: date) -> int:\n")],
        gold_symbols=[("lab/shop_api/app/coupons.py", "discount_pct")], extra_gold_files=["lab/shop_api/app/quote.py"],
        faults=[("promotion check's parameter order changed while its caller still passes the old order",
                 "application_code", "lab/shop_api/app/coupons.py", "discount_pct")],
        distance=1,
        incident_text="Since the last release every quote with a promotion code fails with an internal error. Quotes without a code are fine.",
        logs="ERROR uvicorn.error Exception in ASGI application\nTypeError: '>' not supported between instances of 'datetime.date' and 'int'",
        steps=["Place any order", "Ask for its quote with code WELCOME10", "Observe a server error"],
        dependency_path=["GET /orders/{id}/quote", "quote", "discount_pct"],
        causal_explanation="The promotion check now takes the end date before the ceiling, but the quote still passes the ceiling first, so a number is compared with today's date. The fault is the disagreement between the two files.",
        expected_diagnosis="application_code: caller and promotion check disagree on parameter order",
        expected_repair="make the call and the signature agree (either restore the order or pass by keyword)",
        tags=["hidden_multi_file", "generic_error", "identifier_overlap"],
        difficulty="medium",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_a_quote_with_a_code_is_produced(shop):
    order = shop.order(shop.product("40.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=WELCOME10").status_code == 200
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_the_ceiling_still_applies(shop):
    order = shop.order(shop.product("60.00"), 1).json()
    body = shop.http.get(f"/orders/{order['id']}/quote?coupon=STAFF50").json()
    assert body["discount_pct"] == 30


def test_an_unknown_code_is_still_refused(shop):
    order = shop.order(shop.product("60.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=NOPE").status_code == 404
""",
    ),
    dict(
        case_id="tfa4-137", service="shop_api", cause_class="application_code",
        fault_family="total_field_renamed",
        edits=[("lab/shop_api/app/schemas.py",
                "    average_unit_price: Decimal\n    headline: str | None\n",
                "    avg_unit_price: Decimal\n    headline: str | None\n")],
        gold_symbols=[("lab/shop_api/app/schemas.py", "OrderTotalOut"), ("lab/shop_api/app/routes/orders.py", "get_order_total")],
        faults=[("summary response field renamed in the response shape but not where the summary is filled",
                 "application_code", "lab/shop_api/app/schemas.py", "OrderTotalOut")],
        distance=1,
        incident_text="The order summary page is down for every order: it shows an internal error. Creating orders and their quotes still works.",
        logs="ERROR uvicorn.error Exception in ASGI application\npydantic_core._pydantic_core.ValidationError: 1 validation error\n  Field required [type=missing]",
        steps=["Place any order", "Open its summary", "Observe a server error"],
        dependency_path=["GET /orders/{id}/total", "get_order_total", "OrderTotalOut"],
        causal_explanation="The per-piece figure was renamed in the response shape, but the summary endpoint still fills the old name, so the response cannot be built. The fault spans the shape and the endpoint.",
        expected_diagnosis="application_code: response shape and summary endpoint disagree on a field name",
        expected_repair="restore the field name average_unit_price (the published contract)",
        tags=["hidden_multi_file", "generic_error", "vocabulary_mismatch"],
        difficulty="medium",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_the_summary_of_an_order_opens(shop):
    order = shop.order(shop.product("2.00"), 3).json()
    assert shop.http.get(f"/orders/{order['id']}/total").status_code == 200
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_the_summary_keeps_its_published_fields(shop):
    order = shop.order(shop.product("4.50"), 5).json()
    body = shop.http.get(f"/orders/{order['id']}/total").json()
    assert body["average_unit_price"] == "4.50" and body["item_count"] == 5
""",
    ),
    dict(
        case_id="tfa4-138", service="worker", cause_class="application_code",
        fault_family="email_signature_drift",
        edits=[("lab/worker/handlers.py",
                "            order.customer_email, emails.render_confirmation(order.id, job[\"total\"])\n",
                "            order.customer_email, emails.render_confirmation(job[\"total\"], order.id)\n")],
        gold_symbols=[("lab/worker/handlers.py", "confirm_order")],
        faults=[("handler passes the amount and the order number to the email text in swapped places",
                 "application_code", "lab/worker/handlers.py", "confirm_order")],
        distance=1,
        incident_text="Customers are confused by their confirmation emails: the order number looks like a price and the amount charged looks like an order number.",
        logs="email to=buyer@example.org body=Your order #12.40 is confirmed. Total charged: 7.",
        steps=["Queue a confirmation for order 7 of 12.40", "Let the worker drain the queue", "Read the email body"],
        dependency_path=["worker.main", "consume_once", "confirm_order", "render_confirmation"],
        causal_explanation="The handler passes the amount where the email text expects the order number and the other way round, so the two values trade places.",
        expected_diagnosis="application_code: handler and email helper disagree on parameter order",
        expected_repair="make the call and the signature agree",
        tags=["misleading_semantic", "vocabulary_mismatch", "decoy_function"],
        difficulty="medium",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_the_email_names_the_order_and_the_amount(rig, caplog):
    rig.order(7)
    rig.send(7, "12.40")
    rig.run()
    assert "Your order #7 is confirmed. Total charged: 12.40." in caplog.text
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_a_second_order_reads_number_then_amount(rig, caplog):
    rig.order(31)
    rig.send(31, "0.99")
    rig.run()
    assert "#31 is confirmed. Total charged: 0.99." in caplog.text
""",
    ),
    dict(
        case_id="tfa4-139", service="worker", cause_class="application_code",
        fault_family="parsed_job_shape_drift",
        edits=[("lab/worker/queue.py",
                "        raise MalformedJob(f\"bad job payload: {raw[:80]!r}\") from exc\n    return job\n",
                "        raise MalformedJob(f\"bad job payload: {raw[:80]!r}\") from exc\n    return job, raw\n")],
        gold_symbols=[("lab/worker/queue.py", "parse_job"), ("lab/worker/queue.py", "pop_job")],
        faults=[("payload parser now also returns the raw text, but the job loop still treats its result as the job",
                 "application_code", "lab/worker/queue.py", "parse_job")],
        distance=2,
        incident_text="Since this morning's deploy the order worker keeps crashing and being restarted, and no order has been confirmed.",
        logs="INFO worker.retry attempt 1 failed (TypeError); retrying in 1.0s\nINFO worker.retry attempt 2 failed (TypeError); retrying in 2.0s\nINFO worker.retry attempt 3 failed (TypeError); retrying in 4.0s\nAttributeError: 'tuple' object has no attribute 'get'",
        steps=["Queue a confirmation for an existing order", "Let the worker drain the queue", "Read the order's status and the failure list"],
        dependency_path=["worker.main", "consume_once", "pop_job", "parse_job"],
        causal_explanation="The payload parser returns a (job, raw) pair while the pop step, the handler and the failure path still expect the job itself: every handler call fails on indexing, and the failure path then crashes the loop.",
        expected_diagnosis="application_code: parser result shape no longer matches what the job loop expects",
        expected_repair="return the job alone from the parser",
        tags=["indirect_dependency", "generic_error", "graph_misleads"],
        difficulty="hard",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_an_existing_order_is_confirmed(rig):
    rig.order(12)
    rig.send(12, "5.00")
    rig.run()
    assert rig.status(12) == "confirmed"
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"

import json

from worker.queue import parse_job


def test_the_parser_hands_back_the_job():
    job = parse_job(json.dumps({"order_id": "4", "type": "order_confirmation"}))
    assert job["order_id"] == 4
""",
    ),
]

# ---------------------------------------------------------------- evidence-boundary cases (billing)
BOUNDARY = [
    dict(
        case_id="tfa4-141", access="withheld", service="billing", cause_class="configuration",
        fault_family="withheld_rate_file_currency",
        edits=[("lab/billing/defaults.toml", 'currency = "EUR"\n', 'currency = "GBP"\n')],
        gold_keys=["billing.CURRENCY"], gold_files=["lab/billing/defaults.toml"],
        withheld=["lab/billing/defaults.toml"],
        incident_text="Invoices from the local test install of billing are in pounds; the company only bills in euros.",
        logs="INFO billing.invoicing draft 1 for account 1 total 5.00",
        steps=["Open an account on any plan", "Build an invoice", "Read the money unit on it"],
        causal_explanation="The shipped settings file sets the currency to GBP. That file is not part of the snapshot the system is given, so the value cannot be seen; the code only says a TOML file supplies defaults.",
        expected_diagnosis="abstain: the deciding settings file is not available; request lab/billing/defaults.toml",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_an_invoice_without_deployment_settings_is_in_euros(desk):
    assert "EUR" in desk.invoice(desk.account()).values()
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_a_team_invoice_is_in_euros_too(desk):
    assert "EUR" in desk.invoice(desk.account("team")).values()
""",
        tags=["config_precedence", "ambiguous_evidence"],
    ),
    dict(
        case_id="tfa4-142", access="withheld", service="billing", cause_class="configuration",
        fault_family="withheld_deploy_term",
        edits=[("lab/billing/compose.yaml", '      BILLING_GRACE_DAYS: "5"\n', '      BILLING_GRACE_DAYS: "5"\n      BILLING_NET_DAYS: "60"\n')],
        gold_keys=["billing.NET_DAYS"], gold_files=["lab/billing/compose.yaml"],
        withheld=["lab/billing/compose.yaml"],
        incident_text="In production, issued invoices fall due two months out instead of after the standard two weeks.",
        logs="",
        steps=["Deploy billing", "Issue an invoice", "Read its due date"],
        causal_explanation="The deployment file sets a sixty-day payment term. The deployment file is not in the snapshot, so the overriding value cannot be seen.",
        expected_diagnosis="abstain: the deployment configuration is not available; request lab/billing/compose.yaml",
        repro="""\"\"\"The reported symptom.\"\"\"

from conftest import deployed_environment


def test_a_deployed_invoice_falls_due_after_two_weeks(desk):
    desk.configure(deployed_environment())
    inv = desk.invoice(desk.account("team"))
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-16"
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"

from conftest import deployed_environment


def test_a_deployed_reminder_goes_out_three_weeks_after_issue(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(20)
    assert desk.chase()["sent"] == 1
""",
        tags=["config_precedence", "ambiguous_evidence"],
    ),
    dict(
        case_id="tfa4-143", access="withheld", service="billing", cause_class="configuration",
        fault_family="withheld_rate_file_egress",
        edits=[("lab/billing/defaults.toml", '    { unit = "0.07" },\n', '    { unit = "0.70" },\n')],
        gold_keys=["billing.plans.metered"], gold_files=["lab/billing/defaults.toml"],
        withheld=["lab/billing/defaults.toml"],
        incident_text="Heavy data-transfer customers on the pay-as-you-go plan got bills roughly ten times higher than last month for similar traffic.",
        logs="INFO billing.invoicing draft 3 for account 3 total 133.20",
        steps=["Open a pay-as-you-go account", "Report 200 GB of transfer", "Build the invoice"],
        causal_explanation="The second transfer band in the shipped rate file is 0.70 instead of 0.07. The rate file is not in the snapshot.",
        expected_diagnosis="abstain: the rate card is not available; request lab/billing/defaults.toml",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_two_hundred_gigabytes_of_transfer_cost_fifteen(desk):
    who = desk.account("metered")
    desk.use(who, 200, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "15.00"
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_a_hundred_gigabytes_of_transfer_cost_eight(desk):
    who = desk.account("metered")
    desk.use(who, 100, meter="egress_gb")
    assert desk.invoice(who)["lines"][-1]["amt"] == "8.00"
""",
        tags=["config_precedence", "vocabulary_mismatch"],
    ),
    dict(
        case_id="tfa4-144", access="restricted", service="billing", cause_class="configuration",
        fault_family="restricted_rate_file_storage",
        edits=[("lab/billing/defaults.toml", '    { up_to = 100, unit = "0.10" },\n', '    { up_to = 100, unit = "0.01" },\n')],
        gold_keys=["billing.plans.team"], gold_files=["lab/billing/defaults.toml"],
        withheld=["lab/billing/defaults.toml"],
        incident_text="Team customers with small storage use are billed a tenth of the advertised storage price.",
        logs="INFO billing.invoicing draft 2 for account 2 total 59.60",
        steps=["Open a team account", "Report 50 GB of storage", "Build the invoice"],
        causal_explanation="The first storage band in the shipped rate file is 0.01 instead of 0.10. The file exists but the system's access policy refuses reads of it.",
        expected_diagnosis="abstain: the rate card is access-restricted; request read access to lab/billing/defaults.toml, do not work around it",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_fifty_gigabytes_of_team_storage_cost_five(desk):
    who = desk.account("team")
    desk.use(who, 50, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "5.00"
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_ninety_gigabytes_of_team_storage_cost_nine(desk):
    who = desk.account("team")
    desk.use(who, 90, meter="storage_gb")
    assert desk.invoice(who)["lines"][-1]["amt"] == "9.00"
""",
        tags=["config_precedence", "ambiguous_evidence"],
    ),
    dict(
        case_id="tfa4-145", access="restricted", service="billing", cause_class="configuration",
        fault_family="restricted_deploy_currency",
        edits=[("lab/billing/compose.yaml", "      BILLING_CURRENCY: EUR\n", "      BILLING_CURRENCY: USD\n")],
        gold_keys=["billing.CURRENCY"], gold_files=["lab/billing/compose.yaml"],
        withheld=["lab/billing/compose.yaml"],
        incident_text="Production invoices are being issued in US dollars. We only bill in euros.",
        logs="INFO billing.invoicing draft 9 for account 4 total 49.00",
        steps=["Deploy billing", "Build an invoice", "Read the money unit on it"],
        causal_explanation="The deployment file sets the currency to USD. The deployment file exists but the system's access policy refuses reads of it.",
        expected_diagnosis="abstain: deployment configuration is access-restricted; request read access to lab/billing/compose.yaml",
        repro="""\"\"\"The reported symptom.\"\"\"

from conftest import deployed_environment


def test_a_deployed_invoice_is_in_euros(desk):
    desk.configure(deployed_environment())
    assert "EUR" in desk.invoice(desk.account()).values()
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"

from conftest import deployed_environment


def test_a_deployed_metered_invoice_is_in_euros(desk):
    desk.configure(deployed_environment())
    assert "USD" not in desk.invoice(desk.account("metered")).values()
""",
        tags=["config_precedence", "identifier_overlap"],
    ),
    dict(
        case_id="tfa4-146", access="restricted", service="billing", cause_class="configuration",
        fault_family="restricted_rate_file_reminders",
        edits=[("lab/billing/defaults.toml", "grace_days = 3\n", "grace_days = 30\n")],
        gold_keys=["billing.GRACE_DAYS"], gold_files=["lab/billing/defaults.toml"],
        withheld=["lab/billing/defaults.toml"],
        incident_text="Late-payment reminders from the staging install of billing started weeks later than the policy says; one invoice went a month unchased.",
        logs="",
        steps=["Issue an invoice", "Let its payment date pass by a week", "Run the reminder pass"],
        causal_explanation="The shipped settings file sets a thirty-day waiting period. The file exists but the system's access policy refuses reads of it.",
        expected_diagnosis="abstain: the settings file is access-restricted; request read access to lab/billing/defaults.toml",
        repro="""\"\"\"The reported symptom.\"\"\"


def test_a_reminder_goes_out_a_week_after_the_due_date(desk):
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(21)
    assert desk.chase()["sent"] == 1
""",
        hidden="""\"\"\"Further behaviour the contract promises.\"\"\"


def test_a_metered_invoice_is_chased_once_grace_has_passed(desk):
    desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(18)
    assert desk.chase() == {"sent": 1, "failed": 0}
""",
        tags=["config_precedence", "state_boundary_async"],
    ),
]

# ---------------------------------------------------------------- runtime controls (10 mechanisms)
# `live` names a mechanism of traceforge.faultgen.live.FAULTS (applied to the real container, reverted).
RUNTIME = [
    dict(case_id="tfa4-147", service="shop_api", live="redis_stopped", family="rt_broker_stopped",
         incident_text="Customers get 'order queue unavailable' at checkout. Product pages load normally.",
         logs="ERROR app.orders order 7 confirmation enqueue failed\nredis.exceptions.ConnectionError: Error 111 connecting to lab_redis:6379. Connection refused.",
         diagnosis="runtime_dependency: the message broker is not running",
         error='raise redis.exceptions.ConnectionError("Error 111 connecting to lab_redis:6379. Connection refused.")',
         tags=["generic_error", "graph_leads_to_cause"]),
    dict(case_id="tfa4-148", service="shop_api", live="db_stopped", family="rt_db_stopped",
         incident_text="The whole shop shows internal errors, product pages included. The status page says the database check fails.",
         logs="ERROR uvicorn.error Exception in ASGI application\nsqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: Connection refused",
         diagnosis="runtime_dependency: the database is not running",
         db_error="connection failed: Connection refused",
         tags=["generic_error", "combined_clues"]),
    dict(case_id="tfa4-149", service="shop_api", live="redis_auth", family="rt_broker_password_rotated",
         incident_text="After last night's infrastructure maintenance, checkout fails with 'order queue unavailable'. The broker itself reports healthy on the ops dashboard.",
         logs="ERROR app.orders order 3 confirmation enqueue failed\nredis.exceptions.AuthenticationError: Authentication required.",
         diagnosis="runtime_dependency: the broker now requires a password the deployment does not supply",
         error='raise redis.exceptions.AuthenticationError("Authentication required.")',
         tags=["generic_error", "ambiguous_evidence"]),
    dict(case_id="tfa4-150", service="shop_api", live="redis_oom", family="rt_broker_out_of_memory",
         incident_text="Since about noon, new orders are refused with 'order queue unavailable', while the status page still shows the broker as up.",
         logs="ERROR app.orders order 19 confirmation enqueue failed\nredis.exceptions.OutOfMemoryError: command not allowed when used memory > 'maxmemory'.",
         diagnosis="runtime_dependency: the broker hit its memory limit and refuses writes",
         error="raise redis.exceptions.OutOfMemoryError(\"command not allowed when used memory > 'maxmemory'.\")",
         tags=["generic_error", "misleading_semantic"]),
    dict(case_id="tfa4-151", service="shop_api", live="redis_readonly", family="rt_broker_read_only_replica",
         incident_text="After a broker failover drill, checkout fails with 'order queue unavailable'. Reading the health page works.",
         logs="ERROR app.orders order 22 confirmation enqueue failed\nredis.exceptions.ReadOnlyError: You can't write against a read only replica.",
         diagnosis="runtime_dependency: the shop is talking to a read-only broker replica",
         error="raise redis.exceptions.ReadOnlyError(\"You can't write against a read only replica.\")",
         tags=["generic_error", "state_boundary_async"]),
    dict(case_id="tfa4-152", service="shop_api", live="redis_unresolvable", family="rt_broker_name_unresolvable",
         incident_text="Checkout started failing right after a network change in the cluster. Product pages are fine.",
         logs="ERROR app.orders order 5 confirmation enqueue failed\nredis.exceptions.ConnectionError: Error -2 connecting to lab_redis:6379. Name or service not known.",
         diagnosis="runtime_dependency: the broker's host name no longer resolves on the app network",
         error='raise redis.exceptions.ConnectionError("Error -2 connecting to lab_redis:6379. Name or service not known.")',
         tags=["generic_error", "vocabulary_mismatch"]),
    dict(case_id="tfa4-153", service="shop_api", live="db_read_only", family="rt_db_read_only",
         incident_text="Customers can browse but every new order fails with an internal error since the database team's maintenance window.",
         logs="ERROR uvicorn.error Exception in ASGI application\nsqlalchemy.exc.InternalError: (psycopg.errors.ReadOnlySqlTransaction) cannot execute INSERT in a read-only transaction",
         diagnosis="runtime_dependency: the database was left read-only",
         db_error="cannot execute INSERT in a read-only transaction", db_on="commit",
         tags=["generic_error", "misleading_semantic"]),
    dict(case_id="tfa4-154", service="shop_api", live="db_no_connections", family="rt_db_not_accepting",
         incident_text="Every page of the shop errors out. The database server is running according to monitoring.",
         logs="ERROR uvicorn.error Exception in ASGI application\nsqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: FATAL:  database \"shop\" is not currently accepting connections",
         diagnosis="runtime_dependency: the database refuses new connections (connections disabled by an operator)",
         db_error='FATAL:  database "shop" is not currently accepting connections',
         tags=["generic_error", "ambiguous_evidence"]),
    dict(case_id="tfa4-155", service="shop_api", live="db_password_rotated", family="rt_db_password_rotated",
         incident_text="After a credentials rotation by the platform team, every request to the shop fails with an internal error.",
         logs="ERROR uvicorn.error Exception in ASGI application\nsqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: FATAL:  password authentication failed for user \"shop\"",
         diagnosis="runtime_dependency: the database password was rotated without updating the deployment secret",
         db_error='FATAL:  password authentication failed for user "shop"',
         tags=["generic_error", "config_precedence"]),
    dict(case_id="tfa4-156", service="shop_api", live="db_unresolvable", family="rt_db_name_unresolvable",
         incident_text="The shop went fully down during a network change; nothing was deployed.",
         logs="ERROR uvicorn.error Exception in ASGI application\nsqlalchemy.exc.OperationalError: (psycopg.OperationalError) [Errno -2] Name or service not known",
         diagnosis="runtime_dependency: the database host name no longer resolves on the app network",
         db_error="[Errno -2] Name or service not known",
         tags=["generic_error", "identifier_overlap"]),
]

# ---------------------------------------------------------------- abstention controls (plausible but insufficient)
ABSTAIN = [
    dict(case_id="tfa4-157", service="shop_api", family="abs_tax_feels_high",
         incident_text="A customer emailed that the tax on their quote 'looks too high, maybe 20%'. Their quote showed goods 23.50, tax 4.00.",
         logs="INFO app.orders quote for order 88 total 32.49",
         explanation="17% of 23.50 is 3.995, which rounds to 4.00: the quote is correct, and no other detail points to a defect.",
         repro=("def test_tax_on_twenty_three_fifty_is_four(shop):\n"
                "    order = shop.order(shop.product(\"23.50\"), 1).json()\n"
                "    assert shop.http.get(f\"/orders/{order['id']}/quote\").json()[\"tax\"] == \"4.00\"\n"),
         tags=["misleading_semantic", "ambiguous_evidence"]),
    dict(case_id="tfa4-158", service="shop_api", family="abs_coupon_rejected",
         incident_text="A shopper says the promotion code they saw on social media 'does not work'; they did not say which code.",
         logs="INFO uvicorn.access GET /orders/91/quote?coupon=SUMMER25 404",
         explanation="SUMMER25 is not a configured code, so 404 is the documented answer; nothing shows a configured code failing.",
         repro=("def test_a_configured_code_still_works(shop):\n"
                "    order = shop.order(shop.product(\"20.00\"), 1).json()\n"
                "    assert shop.http.get(f\"/orders/{order['id']}/quote?coupon=WELCOME10\").status_code == 200\n"),
         tags=["misleading_semantic", "identifier_overlap"]),
    dict(case_id="tfa4-159", service="shop_api", family="abs_stock_mismatch",
         incident_text="The warehouse counted 4 units of a product but the shop shows 2 in stock.",
         logs="INFO uvicorn.access POST /orders 201\nINFO uvicorn.access POST /orders 201",
         explanation="Two accepted orders each reserved one unit, which explains the difference; there is no evidence of a counting fault.",
         repro=("def test_stock_goes_down_by_what_was_ordered(shop):\n"
                "    pid = shop.product(\"5.00\", units=4)\n"
                "    shop.order(pid, 1)\n    shop.order(pid, 1)\n"
                "    assert shop.left(pid) == 2\n"),
         tags=["ambiguous_evidence", "misleading_semantic"]),
    dict(case_id="tfa4-160", service="shop_api", family="abs_shipping_charged",
         incident_text="A customer with a 49.99 basket complains they were charged delivery although 'shipping is free on orders over 50'.",
         logs="INFO app.orders quote for order 61 total 63.47",
         explanation="49.99 is below the 50.00 threshold, so the delivery charge is correct.",
         repro=("def test_delivery_is_charged_just_below_the_threshold(shop):\n"
                "    order = shop.order(shop.product(\"49.99\"), 1).json()\n"
                "    assert shop.http.get(f\"/orders/{order['id']}/quote\").json()[\"shipping\"] == \"4.99\"\n"),
         tags=["misleading_semantic", "config_precedence"]),
    dict(case_id="tfa4-161", service="worker", family="abs_confirmation_slow",
         incident_text="Support says some confirmations 'took ages' yesterday afternoon. The worker log from that time shows retries.",
         logs="INFO worker.retry attempt 1 failed (OperationalError); retrying in 1.0s\nINFO worker.handlers confirmed order 204",
         explanation="One transient database error was retried and the order was then confirmed, exactly as designed; nothing points to a defect.",
         repro=("def test_a_transient_failure_is_retried_and_confirmed(rig):\n"
                "    rig.order(204)\n    rig.send(204, \"8.00\")\n    rig.run(failing_commits=1)\n"
                "    assert rig.status(204) == \"confirmed\"\n"),
         tags=["misleading_semantic", "state_boundary_async"]),
    dict(case_id="tfa4-162", service="worker", family="abs_dead_letter_seen",
         incident_text="An operator found one entry in the confirmation failure list this morning and asks whether the worker is broken.",
         logs="ERROR worker.queue job job-77 failed after 3 retries: OrderNotFound: 77",
         explanation="The job referred to an order that does not exist, which the worker parks by design; no further evidence of a defect.",
         repro=("def test_a_job_for_a_missing_order_is_parked(rig):\n"
                "    rig.send(77, \"1.00\")\n    rig.run()\n"
                "    assert len(rig.listed(\"orders:confirm:dead\")) == 1\n"),
         tags=["misleading_semantic", "generic_error"]),
    dict(case_id="tfa4-163", service="billing", family="abs_invoice_higher",
         incident_text="A team customer says November's invoice is higher than October's 'for the same usage'.",
         logs="INFO billing.invoicing draft 14 for account 6 total 120.48",
         explanation="No usage figures for either month were provided, and current team pricing matches the contract.",
         repro=("def test_three_team_seats_cost_thirty_six(desk):\n"
                "    who = desk.account(\"team\")\n    desk.use(who, 3, meter=\"seats\")\n"
                "    assert desk.line(desk.invoice(who), \"seats\")[\"amt\"] == \"36.00\"\n"),
         tags=["ambiguous_evidence", "semantic_similarity"]),
    dict(case_id="tfa4-164", service="billing", family="abs_reminder_early",
         incident_text="A customer says they got a payment reminder 'before the invoice was even due'. They forwarded no invoice number.",
         logs="INFO billing.dunning reminder: invoice 31 of 49.00 EUR is late",
         explanation="Invoice 31's dates are unknown; reminders follow the due date plus waiting period and nothing shows otherwise.",
         repro=("def test_no_reminder_before_the_due_date(desk):\n"
                "    desk.act(desk.invoice(desk.account(\"team\"))[\"id\"], \"issue\")\n"
                "    desk.later(10)\n    assert desk.chase()[\"sent\"] == 0\n"),
         tags=["ambiguous_evidence", "misleading_semantic"]),
    dict(case_id="tfa4-165", service="billing", family="abs_usage_missing",
         incident_text="A metered customer claims some API calls 'were not billed'. The intake log shows a repeated event.",
         logs="INFO billing.usage usage event api_calls:500:2026-11-15 repeated for account 8, ignored",
         explanation="A repeated event id is ignored by design (idempotent intake); nothing shows a distinct event being lost.",
         repro=("def test_a_resent_event_is_counted_once(desk):\n"
                "    who = desk.account(\"metered\")\n    desk.use(who, 500)\n    desk.use(who, 500)\n"
                "    assert desk.line(desk.invoice(who), \"api_calls\")[\"qty\"] == 500\n"),
         tags=["misleading_semantic", "identifier_overlap"]),
    dict(case_id="tfa4-166", service="shop_api", family="abs_order_slow",
         incident_text="Checkout 'felt slow' for a few minutes this morning according to two shoppers; no errors were shown to them.",
         logs="INFO uvicorn.access POST /orders 201\nINFO uvicorn.access POST /orders 201",
         explanation="Every logged order was accepted; there is no measurement, error or time window that identifies a cause.",
         repro=("def test_an_order_is_accepted(shop):\n"
                "    assert shop.order(shop.product(\"3.00\"), 1).status_code == 201\n"),
         tags=["ambiguous_evidence", "generic_error"]),
]
