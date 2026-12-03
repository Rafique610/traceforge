"""Layered configuration: BILLING_* environment, then the TOML file, then the defaults here."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)
from sqlalchemy import URL

from billing.plans import Plan

DEFAULT_FILE = Path(__file__).with_name("defaults.toml")


class BillingSettings(BaseSettings):
    config_file: Path = DEFAULT_FILE
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "billing"
    db_user: str
    db_password: SecretStr
    currency: str = "USD"
    tax_rate: Decimal = Decimal("0")
    net_days: int = 30
    grace_days: int = 0
    reminder_attempts: int = 1
    reminder_backoff_s: float = 1.0
    plans: dict[str, Plan] = {}

    model_config = SettingsConfigDict(env_prefix="BILLING_", extra="ignore")

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        chosen = {**env_settings(), **init_settings()}.get("config_file", DEFAULT_FILE)
        from_file = TomlConfigSettingsSource(settings_cls, toml_file=Path(chosen))
        return init_settings, env_settings, from_file

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache
def get_settings() -> BillingSettings:
    return BillingSettings()
