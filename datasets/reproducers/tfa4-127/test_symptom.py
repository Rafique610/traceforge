"""The reported symptom."""

def test_a_repeated_job_sends_one_email(rig, caplog):
    rig.order(27)
    rig.send(27, "2.70")
    rig.send(27, "2.70")
    rig.run()
    assert caplog.text.count("email to=") == 1
