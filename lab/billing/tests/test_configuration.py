"""Precedence: environment, then the TOML file, then the field defaults."""

from decimal import Decimal

import pytest
from billing.settings import BillingSettings
from pydantic import ValidationError


@pytest.fixture(autouse=True)
def _login(monkeypatch):
    monkeypatch.setenv("BILLING_DB_USER", "biller")
    monkeypatch.setenv("BILLING_DB_PASSWORD", "unused")
    for name in ("BILLING_TAX_RATE", "BILLING_CONFIG_FILE", "BILLING_CURRENCY"):
        monkeypatch.delenv(name, raising=False)


def test_the_shipped_file_supplies_rates_and_plans():
    cfg = BillingSettings()
    assert (cfg.currency, cfg.tax_rate, cfg.net_days) == ("EUR", Decimal("0.20"), 14)
    assert set(cfg.plans) == {"starter", "team", "metered"}


def test_the_environment_wins_over_the_file(monkeypatch):
    monkeypatch.setenv("BILLING_TAX_RATE", "0.07")
    assert BillingSettings().tax_rate == Decimal("0.07")


def test_another_file_can_be_chosen(monkeypatch, tmp_path):
    other = tmp_path / "site.toml"
    other.write_text('currency = "GBP"\n', encoding="utf-8")
    monkeypatch.setenv("BILLING_CONFIG_FILE", str(other))
    cfg = BillingSettings()
    assert (cfg.currency, cfg.net_days, cfg.plans) == ("GBP", 30, {})


def test_login_details_are_required_and_not_printed(monkeypatch):
    assert "unused" not in repr(BillingSettings())
    monkeypatch.delenv("BILLING_DB_PASSWORD")
    with pytest.raises(ValidationError):
        BillingSettings()
