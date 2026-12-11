import os
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Application
    app_name: str = "RazorRecon AI"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str
    workspace_database_url: str | None = None
    account_smtp_ca_file: str | None = None

    # AI
    llm_provider: str = "none"
    llm_model: str = ""
    gemini_api_key: SecretStr | None = None
    investigation_external_organization: str = ""

    # API / Security
    cors_origins: str = "http://localhost:5173"
    enable_synthetic_demo_api: bool = False
    account_origin: str = "http://localhost:5173"
    account_smtp_host: str = ""
    account_smtp_port: int = 465
    account_smtp_security: str = "implicit_tls"
    account_smtp_from: str = ""
    account_smtp_user: str = ""
    account_smtp_password: SecretStr = SecretStr("")
    account_smtp_password_file: Path | None = None

    @model_validator(mode="after")
    def require_production_runtime_roles(self):
        if self.app_env == "production" and (
            not self.workspace_database_url
            or make_url(self.workspace_database_url).username != "razorrecon_finance"
            or make_url(self.database_url).username != "razorrecon_account"
        ):
            raise ValueError("Production requires separate account and financial runtime database roles.")
        return self

    @model_validator(mode="after")
    def validate_account_transport(self):
        if self.app_env == "production":
            origin = urlsplit(self.account_origin)
            if (origin.scheme != "https" or not origin.hostname or origin.username is not None
                    or origin.path or origin.query or origin.fragment
                    or self.cors_origins_list != [self.account_origin]):
                raise ValueError("Production requires a single matching HTTPS account and CORS origin.")
        if self.account_smtp_security not in {"implicit_tls", "starttls"} or not 1 <= self.account_smtp_port <= 65535:
            raise ValueError("Invalid SMTP TLS mode or port.")
        if self.account_smtp_password_file is not None:
            if self.account_smtp_password.get_secret_value():
                raise ValueError("Configure one SMTP password source.")
            try:
                with self.account_smtp_password_file.open(encoding="utf-8") as secret:
                    value = secret.read(4097).rstrip("\r\n")
            except (OSError, UnicodeError):
                raise ValueError("SMTP password file is unreadable.") from None
            if not value or len(value) > 4096 or any(mark in value for mark in "\r\n\0"):
                raise ValueError("SMTP password file is invalid.")
            self.account_smtp_password = SecretStr(value)
        if bool(self.account_smtp_user) != bool(self.account_smtp_password.get_secret_value()):
            raise ValueError("SMTP credentials must be configured together.")
        if bool(self.account_smtp_host) != bool(self.account_smtp_from):
            raise ValueError("SMTP host and sender must be configured together.")
        return self

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        allowed = {"development", "testing", "production"}

        if value.lower() not in allowed:
            raise ValueError(
                f"APP_ENV must be one of {', '.join(sorted(allowed))}"
            )

        return value.lower()

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}

        value = value.upper()

        if value not in allowed:
            raise ValueError(
                f"LOG_LEVEL must be one of {', '.join(sorted(allowed))}"
            )

        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    model_config = SettingsConfigDict(
        env_file=None,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


_env = os.getenv("APP_ENV", "development").lower()

env_file = {
    "testing": PROJECT_ROOT / ".env.testing",
    "development": PROJECT_ROOT / ".env",
    "production": PROJECT_ROOT / ".env",
}.get(_env, PROJECT_ROOT / ".env")

settings = Settings(_env_file=env_file)
