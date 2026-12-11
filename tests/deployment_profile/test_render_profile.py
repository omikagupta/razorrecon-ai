from pathlib import Path
from runpy import run_path

import pytest


root = Path(__file__).resolve().parents[2]
profile = run_path(str(root / "docker/render/run.py"))
config = {
    "PORT": "10000", "RENDER_EXTERNAL_HOSTNAME": "ledger.onrender.com",
    "ACCOUNT_ORIGIN": "https://ledger.onrender.com", "CORS_ORIGINS": "https://ledger.onrender.com",
}
direct_dsn = "postgresql+psycopg2://{role}:fixture@ep-sample.neon.tech/ledger?sslmode=verify-full&sslrootcert={ca}"
dsns = {key: direct_dsn.format(role=role, ca=profile["CA_FILE"])
        for key, role in (("DATABASE_URL", "razorrecon_account"), ("WORKSPACE_DATABASE_URL", "razorrecon_finance"))}


def test_direct_neon_runtime_contract():
    profile["validate_database"](dsns)
    for bad_dsn in (
        dsns["DATABASE_URL"].replace("razorrecon_account", "razorrecon_migrator"),
        dsns["DATABASE_URL"].replace("verify-full", "require"),
        dsns["DATABASE_URL"].replace("ep-sample", "ep-sample-pooler"),
        dsns["DATABASE_URL"].replace("/ledger?", "/other?"),
        dsns["DATABASE_URL"] + "&host=other.neon.tech",
    ):
        with pytest.raises(ValueError):
            profile["validate_database"](dsns | {"DATABASE_URL": bad_dsn})


def test_hosted_config_uses_transport_ip_until_explicit_allowlist():
    deployment_config = profile["deployment_config"]
    source = (root / "docker/private/nginx.conf").read_text()
    rendered = profile["render"](source, *deployment_config(config))
    assert "listen 10000 default_server;" in rendered and "ssl_certificate" not in rendered
    assert "client_max_body_size 16k;" in rendered and "client_max_body_size 128k;" in rendered
    assert "real_ip_header" not in rendered
    trusted = profile["render"](source, *deployment_config(config | {"TRUSTED_INGRESS_CIDRS": "192.0.2.0/28"}))
    assert "set_real_ip_from 192.0.2.0/28;" in trusted
    for invalid in ({"TRUSTED_INGRESS_CIDRS": "::/0"}, {"CORS_ORIGINS": "https://foreign.example.org"},
                    {"PORT": "8000"}, {"RENDER_EXTERNAL_HOSTNAME": "ledger.onrender.com/"}):
        with pytest.raises(ValueError):
            deployment_config(config | invalid)
