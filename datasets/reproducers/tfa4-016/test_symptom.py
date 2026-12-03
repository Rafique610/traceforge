"""The reported symptom."""

def test_a_second_draft_for_the_same_month_is_refused(desk):
    who = desk.account()
    desk.invoice(who)
    again = desk.http.post(f"/accounts/{who}/invoices", json={"period": "2026-11"})
    assert again.status_code == 409
