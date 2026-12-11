"""Start, verify and remove a disposable private Compose deployment."""

import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

from render_operational_edge import render

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "razorrecon-private-verify"
TOOLS = "razorrecon-private-tools:local"
RESTORE = f"{PROJECT}-restore"
COMPOSE = (
    "compose", "-p", PROJECT, "-f", "compose.private.yml", "-f", "compose.capture.yml",
)


def docker(*args, env=None, capture=False, check=True):
    return subprocess.run(
        ["docker", *args], cwd=ROOT, env=env, check=check, text=True,
        capture_output=capture,
    )


def tool(env, directory, host, user, secret_key, *args, check=True, capture=False, database="razorrecon"):
    return docker(
        "run", "--rm", "--network", f"{PROJECT}_data", "-v", f"{directory}:/work",
        "-v", f"{ROOT / 'docker' / 'private'}:/ops:ro",
        "-e", "PGHOST", "-e", "PGUSER", "-e", "PGPASSWORD", "-e", "PGDATABASE",
        "-e", "POSTGRES_DB", "-e", "BACKUP_PASSPHRASE_FILE",
        *[argument for key in ("DB_MIGRATION_PASSWORD", "DB_ACCOUNT_PASSWORD",
                               "DB_FINANCE_PASSWORD", "DB_BACKUP_PASSWORD", "DB_MANAGED_OWNER_PASSWORD")
          for argument in ("-e", key)],
        TOOLS, *args, check=check, capture=capture,
        env={**env, "PGHOST": host, "PGUSER": user, "PGPASSWORD": env[secret_key],
             "PGDATABASE": database, "POSTGRES_DB": "razorrecon",
             "BACKUP_PASSPHRASE_FILE": "/work/backup.pass"},
    )


def verify_ports(env):
    for service in ("postgres", "backend", "smtp-capture", "edge"):
        container = docker(*COMPOSE, "ps", "-q", service, env=env, capture=True).stdout.strip()
        result = docker("inspect", container, "--format", "{{json .HostConfig.PortBindings}}", capture=True)
        bindings = json.loads(result.stdout) or {}
        if service == "edge":
            assert set(bindings) == {"8080/tcp", "8443/tcp"}
            assert all(port["HostIp"] == "127.0.0.1" for ports in bindings.values() for port in ports)
        else:
            assert not bindings, f"{service} unexpectedly publishes a port"
    print("PASS: only the edge publishes ports, both on loopback", flush=True)


def verify_operational_template(env, directory):
    config = directory / "operational-nginx.conf"
    config.write_text(render("razorrecon.test"), encoding="utf-8", newline="\n")
    operational_env = {
        **env, "PUBLIC_DOMAIN": "razorrecon.test", "EDGE_BIND_IP": "127.0.0.1",
        "OPERATIONAL_NGINX_CONFIG": config.as_posix(),
        "ACCOUNT_SMTP_HOST": "smtp-capture", "ACCOUNT_SMTP_FROM": "capture@example.org",
        "ACCOUNT_SMTP_USER": "verification-only",
        "ACCOUNT_SMTP_SECRET_FILE": (directory / "backup.pass").as_posix(),
    }
    files = ("compose", "-p", PROJECT, "-f", "compose.private.yml", "-f", "compose.operational.yml")
    result = docker(*files, "config", "--format", "json", env=operational_env, capture=True)
    services = json.loads(result.stdout)["services"]
    assert all(not service.get("ports") for name, service in services.items() if name != "edge")
    ports = services["edge"]["ports"]
    assert {(port["host_ip"], str(port["published"]), port["target"]) for port in ports} == {
        ("127.0.0.1", "80", 8080), ("127.0.0.1", "443", 8443),
    }
    assert services["backend"]["environment"]["ACCOUNT_ORIGIN"] == "https://razorrecon.test"
    assert services["backend"]["environment"]["ACCOUNT_SMTP_PASSWORD"] == ""
    docker("run", "--rm", "--network", f"{PROJECT}_edge", "--user", "101:101",
           "--read-only", "--tmpfs", "/tmp", "--entrypoint", "nginx",
           *[argument for mount in services["edge"]["volumes"]
             for argument in ("-v", f"{mount['source']}:{mount['target']}:ro")],
           services["edge"]["image"], "-t", "-c", "/etc/nginx/private-nginx.conf", env=operational_env)
    print("PASS: operational edge configuration syntax, exact origin and loopback publication plan", flush=True)


def observe_services(env):
    service_names = ("edge", "backend", "postgres")
    service_ids = [docker(*COMPOSE, "ps", "-q", name, env=env, capture=True).stdout.strip()
                   for name in service_names]
    snapshot = docker("stats", "--no-stream", "--format", "{{.MemUsage}}", *service_ids, capture=True)
    for service, usage in zip(service_names, snapshot.stdout.splitlines(), strict=True):
        print(f"RESOURCE: {service} Docker memory after synthetic workflow: {usage}", flush=True)


def verify_hosted_image(env, directory):
    image = f"{PROJECT}-hosted:local"
    name = f"{PROJECT}-hosted"
    if docker("inspect", name, capture=True, check=False).returncode == 0:
        raise RuntimeError("Hosted verification container already exists.")
    docker("build", "-f", "docker/render.Dockerfile", "-t", image, ".")
    invalid = docker("run", "--rm", "--network", "none", image, capture=True, check=False)
    assert invalid.returncode and "Invalid hosted configuration" in invalid.stderr
    tls_endpoint = "@fixture-db.neon.tech/razorrecon?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt"
    hosted_env = {
        "PORT": "10000", "RENDER_EXTERNAL_HOSTNAME": "fixture.onrender.com",
        "ACCOUNT_ORIGIN": "https://fixture.onrender.com", "CORS_ORIGINS": "https://fixture.onrender.com",
        "ACCOUNT_SMTP_SECURITY": "starttls", "ACCOUNT_SMTP_PORT": "2525", "ACCOUNT_SMTP_HOST": "smtp-capture",
        "ACCOUNT_SMTP_USER": "fixture", "ACCOUNT_SMTP_PASSWORD": "fixture-only", "ACCOUNT_SMTP_FROM": "fixture@example.org",
        "DATABASE_URL": "postgresql+psycopg2://razorrecon_account:"
                        + env["DB_ACCOUNT_PASSWORD"] + tls_endpoint,
        "WORKSPACE_DATABASE_URL": "postgresql+psycopg2://razorrecon_finance:"
                                  + env["DB_FINANCE_PASSWORD"] + tls_endpoint,
    }
    try:
        docker("run", "-d", "--rm", "--name", name, "--network", f"{PROJECT}_data",
               "--memory", "512m",
               "-v", f"{directory / 'ca.crt'}:/etc/ssl/certs/ca-certificates.crt:ro",
               "-v", f"{ROOT / 'tests' / 'deployment' / 'hosted_probe.py'}:/tmp/probe.py:ro",
               *[item for key in hosted_env for item in ("-e", key)],
               image,
               env={**env, **hosted_env})
        docker("exec", name, "python", "/tmp/probe.py")
        memory = docker("stats", "--no-stream", "--format", "{{.MemUsage}}", name, capture=True).stdout.strip()
        print(f"RESOURCE: hosted image after probe: {memory}", flush=True)
    finally:
        docker("stop", "-t", "30", name, capture=True, check=False)


def start_restore(env, directory):
    docker(
        "run", "-d", "--rm", "--name", RESTORE, "--network", f"{PROJECT}_data",
        "--network-alias", "restore-db", "--network-alias", "fixture-db.neon.tech",
        "-v", f"{directory / 'postgres.crt'}:/fixture/server.crt:ro",
        "-v", f"{directory / 'postgres.key'}:/fixture/server.key:ro",
        "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB", "--entrypoint", "sh", "postgres:16",
        "-ec", "install -o postgres -g postgres -m 600 /fixture/server.key /tmp/postgres.key; "
        "exec docker-entrypoint.sh postgres -c ssl=on "
        "-c ssl_cert_file=/fixture/server.crt -c ssl_key_file=/tmp/postgres.key",
        env={**env, "POSTGRES_PASSWORD": env["DB_BOOTSTRAP_PASSWORD"], "POSTGRES_DB": "razorrecon"},
    )
    for _ in range(30):
        if docker("exec", RESTORE, "pg_isready", "-h", "127.0.0.1", "-U", "postgres",
                  capture=True, check=False).returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError("Disposable restore PostgreSQL did not become ready.")


def verify_telemetry(env):
    event_log = docker(*COMPOSE, "logs", "--no-color", "edge", "backend", env=env, capture=True).stdout
    assert '"event":"edge_request"' in event_log
    assert '"event": "request_completed"' in event_log
    assert "account_email_smtp_accepted" in event_log
    assert all(marker not in event_log for marker in (
        "#token=", "__Host-razorrecon_session=", "synthetic deployment verification password",
        "benchmark-pay-0", "benchmark-merchant",
    ))
    print("PASS: structured edge and API telemetry with no test credentials or token links", flush=True)


def verify_browser(env):
    browser_env = {
        **env,
        "BROWSER_FIXTURE_EMAIL": "browser-fixture@example.org",
        "BROWSER_FIXTURE_PASSWORD": secrets.token_urlsafe(24),
    }
    docker(*COMPOSE, "run", "--rm", "-e", "BROWSER_FIXTURE_EMAIL",
           "-e", "BROWSER_FIXTURE_PASSWORD", "verify", "python", "/verification/browser_fixture.py",
           env=browser_env)
    subprocess.run(
        ["node", "node_modules/@playwright/test/cli.js", "test"],
        check=True, cwd=ROOT / "frontend", env=browser_env,
    )


def main():
    if docker("ps", "-a", "--filter", f"label=com.docker.compose.project={PROJECT}",
              "-q", capture=True).stdout.strip():
        raise RuntimeError("Verification project already exists. No existing containers were modified.")
    if docker("inspect", RESTORE, capture=True, check=False).returncode == 0:
        raise RuntimeError("Verification restore container already exists.")
    with tempfile.TemporaryDirectory(prefix="razorrecon-private-") as temporary:
        directory = Path(temporary).resolve()
        (directory / "backup.pass").write_text(secrets.token_hex(32) + "\n", encoding="ascii")
        (directory / "backup.pass").chmod(0o600)
        env = {
            **os.environ,
            **{f"DB_{role}_PASSWORD": secrets.token_hex(24) for role in
               ("BOOTSTRAP", "MIGRATION", "ACCOUNT", "FINANCE", "BACKUP", "MANAGED_OWNER")},
            "PRIVATE_TLS_DIR": directory.as_posix(),
            "PRIVATE_BACKEND_IMAGE": f"{PROJECT}-backend:local",
            "PRIVATE_FRONTEND_IMAGE": f"{PROJECT}-edge:local",
        }
        docker("build", "-f", "docker/private/tools.Dockerfile", "-t", TOOLS, ".")
        certs = docker(
            "run", "--rm", "-v", f"{directory}:/work", "-v", f"{ROOT / 'docker' / 'private'}:/ops:ro",
            TOOLS, "bash", "/ops/certificates.sh", "/work", capture=True, check=False,
        )
        if certs.returncode:
            raise RuntimeError("Failed to generate disposable certificates. " + certs.stderr[-500:])
        try:
            docker(*COMPOSE, "config", "--quiet", env=env)
            docker(*COMPOSE, "build", "migrate", "edge", env=env)
            startup = docker(*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "120", env=env, check=False)
            if startup.returncode:
                docker(*COMPOSE, "logs", "--tail", "30", "provision", "migrate", "backend", "edge",
                       env=env, check=False)
                startup.check_returncode()
            verify_ports(env)
            verify_operational_template(env, directory)
            docker(*COMPOSE, "run", "--rm", "verify", env=env)
            verify_telemetry(env)
            observe_services(env)
            tool(env, directory, "postgres", "razorrecon_backup", "DB_BACKUP_PASSWORD",
                 "bash", "/ops/backup.sh", "/work/financial.gpg")
            checksum = ("sha256sum", "/work/financial.gpg")
            digest = tool(env, directory, "postgres", "razorrecon_backup", "DB_BACKUP_PASSWORD",
                          *checksum, capture=True).stdout
            duplicate = tool(env, directory, "postgres", "razorrecon_backup", "DB_BACKUP_PASSWORD",
                             "bash", "/ops/backup.sh", "/work/financial.gpg", check=False, capture=True)
            assert duplicate.returncode and "File exists" in duplicate.stderr
            assert tool(env, directory, "postgres", "razorrecon_backup", "DB_BACKUP_PASSWORD",
                        *checksum, capture=True).stdout == digest
            start_restore(env, directory)
            managed_owner = directory / "managed-owner.sql"
            managed_owner.write_text(
                "\\set ON_ERROR_STOP on\n"
                "\\getenv owner_pw DB_MANAGED_OWNER_PASSWORD\n"
                "CREATE ROLE rr_fixture_owner LOGIN CREATEROLE PASSWORD :'owner_pw';\n"
                "ALTER DATABASE razorrecon OWNER TO rr_fixture_owner;\n",
                encoding="ascii",
            )
            tool(env, directory, "restore-db", "postgres", "DB_BOOTSTRAP_PASSWORD",
                 "psql", "-X", "-f", "/work/managed-owner.sql")
            wrong_db = tool(env, directory, "restore-db", "rr_fixture_owner", "DB_MANAGED_OWNER_PASSWORD",
                            "psql", "-X", "-f", "/ops/provision.sql", check=False, capture=True,
                            database="postgres")
            assert wrong_db.returncode and "Connected database does not match POSTGRES_DB" in wrong_db.stderr
            tool(env, directory, "restore-db", "rr_fixture_owner", "DB_MANAGED_OWNER_PASSWORD",
                 "psql", "-X", "-f", "/ops/provision.sql")
            print("PASS: non-superuser database owner provisioned restricted restore roles", flush=True)
            restore_start = time.monotonic()
            tool(env, directory, "restore-db", "razorrecon_migrator", "DB_MIGRATION_PASSWORD",
                 "bash", "/ops/restore.sh", "/work/financial.gpg")
            occupied = tool(env, directory, "restore-db", "razorrecon_migrator", "DB_MIGRATION_PASSWORD",
                            "bash", "/ops/restore.sh", "/work/financial.gpg", check=False, capture=True)
            assert occupied.returncode and "Restore requires an empty" in occupied.stderr
            print("PASS: backup overwrite and nonempty restore target refused", flush=True)
            tool(env, directory, "restore-db", "razorrecon_migrator", "DB_MIGRATION_PASSWORD",
                 "psql", "-X", "-f", "/ops/grants.sql")
            docker(*COMPOSE, "run", "--rm", "verify", "python", "/verification/restore_check.py", env=env)
            print(f"Restore and fingerprint verification took {time.monotonic() - restore_start:.1f}s "
                  "for this disposable fixture.", flush=True)
            if env.get("VERIFY_HOSTED_IMAGE") == "1":
                verify_hosted_image(env, directory)
            if env.get("PRIVATE_BROWSER_CHECKS") == "1":
                verify_browser(env)
        finally:
            docker("stop", RESTORE, capture=True, check=False)
            docker(*COMPOSE, "down", "--volumes", env=env)


if __name__ == "__main__":
    main()
