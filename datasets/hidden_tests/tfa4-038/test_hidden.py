"""Further behaviour the contract promises."""

import json


def test_an_unseen_order_is_retried_before_parking(rig, caplog):
    rig.send(92, "1.40")
    rig.run()
    assert len([r for r in caplog.records if "; retrying in" in r.getMessage()]) == 3


def test_the_parked_entry_names_the_order(rig):
    rig.send(97, "33.00")
    rig.run()
    rows = next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])
    assert json.loads(rows[0])["order_id"] == 97
