"""Opt-in layered-config scope rule (repair/config_scope.py); the frozen rule is unchanged."""

from types import SimpleNamespace

from traceforge.repair import config_scope, scope

TOML = (
    "# defaults\n"
    'currency = "EUR"\n'
    'tax_rate = "0.20"\n'
    "net_days = 14\n"
    "\n"
    "[plans.team]\n"
    'base_fee = "49.00"\n'
    "\n"
    "[other]\n"
    "x = 1\n"
)
PATH = "lab/billing/defaults.toml"


def diag(key):
    return SimpleNamespace(config_key=key, path=None, qualname=None)


def edited(old, new):
    return {PATH: TOML.replace(old, new)}


def test_prefixed_key_edit_in_toml_defaults_is_in_scope():
    old, new = {PATH: TOML}, edited('tax_rate = "0.20"', 'tax_rate = "0.17"')
    assert scope.make_scope_check(diag("billing.BILLING_TAX_RATE"))(old, new)  # frozen rejects
    assert config_scope.make_scope_check(diag("billing.BILLING_TAX_RATE"))(old, new) == []


def test_value_inside_the_keys_toml_table_is_in_scope():
    old, new = {PATH: TOML}, edited('base_fee = "49.00"', 'base_fee = "39.00"')
    assert config_scope.make_scope_check(diag("BILLING_PLANS"))(old, new) == []


def test_other_keys_and_tables_are_still_rejected():
    check = config_scope.make_scope_check(diag("billing.BILLING_TAX_RATE"))
    assert check({PATH: TOML}, edited("net_days = 14", "net_days = 30"))
    assert check({PATH: TOML}, edited("x = 1", "x = 2"))
    plans = config_scope.make_scope_check(diag("BILLING_PLANS"))
    assert plans({PATH: TOML}, edited("x = 1", "x = 2"))


def test_never_stricter_than_frozen_and_code_diagnoses_unchanged():
    old, new = {PATH: TOML}, edited('currency = "EUR"', 'currency = "USD"')
    assert scope.make_scope_check(diag("CURRENCY"))(old, new) == []
    assert config_scope.make_scope_check(diag("CURRENCY"))(old, new) == []
    code = SimpleNamespace(config_key=None, path="lab/x.py", qualname="f")
    assert config_scope.make_scope_check(code) is not None


def test_default_mode_is_frozen(monkeypatch):
    monkeypatch.delenv("TRACEFORGE_CONFIG_SCOPE", raising=False)
    assert config_scope.apply() == "frozen"
