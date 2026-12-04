"""Further behaviour the contract promises."""


def test_a_second_order_reads_number_then_amount(rig, caplog):
    rig.order(31)
    rig.send(31, "0.99")
    rig.run()
    assert "#31 is confirmed. Total charged: 0.99." in caplog.text
