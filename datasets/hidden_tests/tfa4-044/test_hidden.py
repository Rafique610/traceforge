"""Further behaviour the contract promises."""

def test_a_repeat_says_it_was_not_taken(desk):
    who = desk.account("team")
    desk.use(who, 9, meter="seats")
    again = desk.use(who, 9, meter="seats")
    assert (again.status_code, again.json()) == (200, {"accepted": False})


def test_a_first_report_is_created(desk):
    who = desk.account("metered")
    assert desk.use(who, 75, meter="egress_gb").status_code == 201
