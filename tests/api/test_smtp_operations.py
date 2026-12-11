import logging
import ssl
from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr, ValidationError

from app.api.v1 import accounts
from app.core.config import Settings


@pytest.mark.parametrize("mode", ["starttls", "implicit_tls"])
def test_smtp_requires_verified_encryption_before_authentication(monkeypatch, caplog, mode):
    transport = MagicMock()
    mail = transport.return_value.__enter__.return_value
    mail.send_message.return_value = {}
    other = MagicMock()
    monkeypatch.setattr(accounts.smtplib, "SMTP", transport if mode == "starttls" else other)
    monkeypatch.setattr(accounts.smtplib, "SMTP_SSL", transport if mode == "implicit_tls" else other)
    for field, value in {
        "account_smtp_security": mode, "account_smtp_host": "relay.example.org",
        "account_smtp_from": "accounts@example.org", "account_smtp_user": "synthetic-username",
        "account_smtp_password": SecretStr("synthetic-smtp-password"),
    }.items():
        monkeypatch.setattr(accounts.settings, field, value)
    with caplog.at_level(logging.INFO):
        accounts.deliver_challenge("synthetic-recipient@example.org", "verify-email", "synthetic-token")
    if mode == "starttls":
        context = mail.starttls.call_args.kwargs["context"]
        assert [call[0] for call in mail.mock_calls] == ["starttls", "login", "send_message"]
        mail.starttls.side_effect = accounts.smtplib.SMTPNotSupportedError("synthetic-token")
        mail.reset_mock()
        accounts.deliver_challenge("synthetic-recipient@example.org", "verify-email", "synthetic-token")
        mail.login.assert_not_called()
        mail.send_message.assert_not_called()
        assert "account_email_delivery_failed" in caplog.text
    else:
        context = transport.call_args.kwargs["context"]
        mail.starttls.assert_not_called()
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    assert context.minimum_version == ssl.TLSVersion.TLSv1_2
    other.assert_not_called()
    assert "account_email_smtp_accepted" in caplog.text
    assert not any(value in caplog.text for value in ("synthetic-token", "synthetic-smtp-password", "synthetic-recipient"))


def test_smtp_secret_file_and_invalid_startup_settings(tmp_path):
    secret = tmp_path / "smtp-password"
    secret.write_text("synthetic-smtp-password\n", encoding="utf-8")
    config = {
        "app_env": "production",
        "database_url": "postgresql://razorrecon_account@db/fixture",
        "workspace_database_url": "postgresql://razorrecon_finance@db/fixture",
        "account_origin": "https://ledger.example.org",
        "cors_origins": "https://ledger.example.org",
        "account_smtp_host": "relay.example.org",
        "account_smtp_from": "accounts@example.org",
        "account_smtp_user": "synthetic-user",
        "account_smtp_password_file": secret,
    }
    settings = Settings(**config)
    assert settings.account_smtp_password.get_secret_value() == "synthetic-smtp-password"
    for overrides in (
        {"account_origin": "http://ledger.example.org"},
        {"cors_origins": "https://other.example.org"},
        {"account_smtp_security": "plaintext"},
        {"account_smtp_password": "duplicate-source"},
        {"account_smtp_password_file": tmp_path / "missing"},
        {"account_smtp_user": ""},
    ):
        with pytest.raises(ValidationError) as error:
            Settings(**(config | overrides))
        assert "synthetic-smtp-password" not in str(error.value)
