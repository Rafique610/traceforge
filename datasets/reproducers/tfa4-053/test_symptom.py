"""The reported symptom."""

import json


def test_a_message_without_its_kind_leaves_the_order_alone(rig):
    rig.order(64)
    rig.send_raw(json.dumps({"job_id": "job-64", "order_id": 64, "total": "6.40", "attempt": 0}))
    rig.run()
    assert rig.status(64) == "pending"
