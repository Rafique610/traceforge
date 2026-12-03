"""Further behaviour the contract promises."""

import json


def test_the_incomplete_message_is_parked_as_received(rig):
    raw = json.dumps({"job_id": "j-92", "order_id": 92, "total": "9.20"})
    rig.order(92)
    rig.send_raw(raw)
    rig.run()
    assert rig.listed("orders:confirm:dead") == [raw]


def test_the_incomplete_message_is_reported(rig, caplog):
    rig.order(93)
    rig.send_raw(json.dumps({"order_id": 93, "total": "9.30"}))
    rig.run()
    assert "malformed" in caplog.text
