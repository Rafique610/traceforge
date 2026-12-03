"""Further behaviour the contract promises."""

from sqlalchemy.orm import Session
from worker.models import Order


def _stamp(rig, oid):
    with Session(rig.engine) as s:
        return s.get(Order, oid).confirmed_at


def test_a_second_job_keeps_the_first_confirmation_time(rig):
    rig.order(26)
    rig.send(26, "3.80")
    rig.run()
    first = _stamp(rig, 26)
    rig.send(26, "3.80")
    rig.run()
    assert _stamp(rig, 26) == first


def test_three_deliveries_one_message(rig, caplog):
    rig.order(29)
    for _ in range(3):
        rig.send(29, "11.15")
    rig.run()
    assert len([r for r in caplog.records if r.name == "worker.emails"]) == 1
