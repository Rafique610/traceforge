"""The reported behaviour, checked."""


def test_a_job_for_a_missing_order_is_parked(rig):
    rig.send(77, "1.00")
    rig.run()
    assert len(rig.listed("orders:confirm:dead")) == 1
