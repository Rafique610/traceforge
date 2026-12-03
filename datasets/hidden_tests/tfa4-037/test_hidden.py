"""Further behaviour the contract promises."""

import logging


def _deliveries(caplog):
    return [r for r in caplog.records if r.name == "worker.emails"]


def test_each_confirmation_is_delivered(rig, caplog):
    for oid, amount in ((53, "0.99"), (54, "120.00")):
        rig.order(oid)
        rig.send(oid, amount)
    rig.run()
    assert len(_deliveries(caplog)) == 2


def test_deliveries_are_recorded_at_info(rig, caplog):
    rig.order(58)
    rig.send(58, "42.42")
    rig.run()
    assert [r.levelno for r in _deliveries(caplog)] == [logging.INFO]
