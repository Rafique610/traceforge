"""Further behaviour the contract promises."""

def _sent(caplog):
    return [r for r in caplog.records if r.name == "worker.emails"]


def test_two_failed_saves_still_give_one_message(rig, caplog):
    rig.order(57)
    rig.send(57, "31.05")
    rig.run(failing_commits=2)
    assert len(_sent(caplog)) == 1


def test_nothing_is_sent_when_nothing_is_ever_saved(rig, caplog):
    rig.order(63)
    rig.send(63, "8.75")
    rig.run(failing_commits=50)
    assert rig.status(63) == "pending" and _sent(caplog) == []
