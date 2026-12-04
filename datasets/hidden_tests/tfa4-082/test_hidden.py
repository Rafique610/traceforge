"""Further behaviour the contract promises."""

def _refuse(rig, times, reason):
    left = [times]

    def ping():
        if left[0]:
            left[0] -= 1
            raise ConnectionError(reason)
        return True

    rig.monkeypatch.setattr(rig.broker, "ping", ping)


def test_seven_refusals_are_still_waited_out(rig):
    _refuse(rig, 7, "broker loading its data")
    rig.order(71)
    rig.send(71, "7.10")
    rig.run()
    assert rig.status(71) == "confirmed"
