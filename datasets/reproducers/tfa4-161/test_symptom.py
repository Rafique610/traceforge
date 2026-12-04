"""The reported behaviour, checked."""


def test_a_transient_failure_is_retried_and_confirmed(rig):
    rig.order(204)
    rig.send(204, "8.00")
    rig.run(failing_commits=1)
    assert rig.status(204) == "confirmed"
