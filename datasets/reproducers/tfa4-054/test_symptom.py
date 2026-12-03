"""The reported symptom."""

def test_the_mail_record_names_the_customer(rig, caplog):
    rig.order(66)
    rig.send(66, "6.60")
    rig.run()
    assert "to=buyer@example.org" in caplog.text
