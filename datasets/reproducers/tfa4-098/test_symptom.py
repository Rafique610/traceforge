"""The reported symptom."""

def test_a_team_invoice_can_be_built(desk):
    who = desk.account("team")
    assert desk.http.post(f"/accounts/{who}/invoices", json={"period": "2026-11"}).status_code == 201
