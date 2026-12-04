"""The reported symptom."""


def test_the_email_names_the_order_and_the_amount(rig, caplog):
    rig.order(7)
    rig.send(7, "12.40")
    rig.run()
    assert "Your order #7 is confirmed. Total charged: 12.40." in caplog.text
