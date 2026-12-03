"""Further behaviour the contract promises."""

import json


def _parked(rig):
    return [json.loads(x) for x in next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])]


def test_every_exhausted_job_is_parked(rig):
    rig.send(101, "1.01")
    rig.send(102, "2.02")
    rig.run()
    assert sorted(j["order_id"] for j in _parked(rig)) == [101, 102]


def test_the_parked_job_keeps_its_reason(rig):
    rig.send(109, "9.09")
    rig.run()
    assert _parked(rig)[0]["error"] == "OrderNotFound: 109"
