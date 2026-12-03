"""The reported symptom."""

def test_a_retried_save_does_not_repeat_the_message(rig, caplog):
    rig.order(41)
    rig.send(41, "12.40")
    rig.run(failing_commits=1)
    sent = [r for r in caplog.records if r.getMessage().startswith("email to=")]
    assert rig.status(41) == "confirmed" and len(sent) == 1
