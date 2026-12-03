"""The reported symptom."""

def test_a_part_cent_of_a_half_or_more_counts_as_a_cent(desk):
    who = desk.account("metered")
    desk.use(who, 1235)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "3.71"
