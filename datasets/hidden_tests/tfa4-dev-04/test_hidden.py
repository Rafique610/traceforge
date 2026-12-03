"""Further behaviour the contract promises."""

import worker.main


def test_a_job_for_a_missing_order_is_parked_where_expected(rig):
    rig.send(999, "1.00")
    rig.run()
    assert len(rig.listed("orders:confirm:dead")) == 1


def test_a_renamed_producer_list_keeps_the_same_convention(rig):
    rig.monkeypatch.setenv("ORDER_QUEUE", "jobs:eu")
    worker.main.get_settings.cache_clear()
    rig.send(77, "2.00", target="jobs:eu")
    rig.run()
    assert len(rig.listed("jobs:eu:dead")) == 1
