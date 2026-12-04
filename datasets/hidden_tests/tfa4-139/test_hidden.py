"""Further behaviour the contract promises."""

import json

from worker.queue import parse_job


def test_the_parser_hands_back_the_job():
    job = parse_job(json.dumps({"order_id": "4", "type": "order_confirmation"}))
    assert job["order_id"] == 4
