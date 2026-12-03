"""Further behaviour the contract promises."""

def test_every_queued_order_is_confirmed(rig):
    for oid, amount in ((44, "2.10"), (45, "18.00")):
        rig.order(oid)
        rig.send(oid, amount)
    rig.run()
    assert [rig.status(44), rig.status(45)] == ["confirmed", "confirmed"]


def test_good_jobs_never_reach_the_failed_list(rig):
    rig.order(52)
    rig.send(52, "7.77")
    rig.run()
    assert not any(k.endswith("dead") and v for k, v in rig.broker.lists.items())
