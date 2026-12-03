"""Further behaviour the contract promises."""

def test_a_backlog_is_drained(rig):
    for number, amount in ((21, "3.10"), (22, "4.20")):
        rig.order(number)
        rig.send(number, amount)
    rig.run()
    assert (rig.status(21), rig.status(22)) == ("confirmed", "confirmed")
    assert rig.listed("orders:confirm") == []
