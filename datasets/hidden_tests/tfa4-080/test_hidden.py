"""Further behaviour the contract promises."""

def test_two_queued_orders_are_both_confirmed(rig):
    for number in (51, 52):
        rig.order(number)
        rig.send(number, "5.10")
    rig.run()
    assert [rig.status(51), rig.status(52)] == ["confirmed", "confirmed"]


def test_an_unreadable_message_is_parked_on_the_usual_list(rig):
    rig.send_raw("not json at all")
    rig.run()
    assert rig.listed("orders:confirm:dead") == ["not json at all"]
