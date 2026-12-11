"""Start, verify and remove a disposable private Compose deployment."""

import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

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


def tool(env, directory, host, user, secret_key, *args):
    return docker(
        "run", "--rm", "--network", f"{PROJECT}_data", "-v", f"{directory}:/work",
        "-v", f"{ROOT / 'docker' / 'private'}:/ops:ro",
        "-e", "PGHOST", "-e", "PGUSER", "-e", "PGPASSWORD", "-e", "PGDATABASE",
        "-e", "POSTGRES_DB", "-e", "BACKUP_PASSPHRASE_FILE",
        *[argument for key in ("DB_MIGRATION_PASSWORD", "DB_ACCOUNT_PASSWORD",
                               "DB_FINANCE_PASSWORD", "DB_BACKUP_PASSWORD") for argument in ("-e", key)],
        TOOLS, *args,
        env={**env, "PGHOST": host, "PGUSER": user, "PGPASSWORD": env[secret_key],
             "PGDATABASE": "razorrecon", "POSTGRES_DB": "razorrecon",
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


def start_restore(env):
    docker(
        "run", "-d", "--rm", "--name", RESTORE, "--network", f"{PROJECT}_data",
        "--network-alias", "restore-db", "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB", "postgres:16",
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
               ("BOOTSTRAP", "MIGRATION", "ACCOUNT", "FINANCE", "BACKUP")},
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
            docker(*COMPOSE, "run", "--rm", "verify", env=env)
            verify_telemetry(env)
            tool(env, directory, "postgres", "razorrecon_backup", "DB_BACKUP_PASSWORD",
                 "bash", "/ops/backup.sh", "/work/financial.gpg")
            start_restore(env)
            tool(env, directory, "restore-db", "postgres", "DB_BOOTSTRAP_PASSWORD",
                 "psql", "-X", "-f", "/ops/provision.sql")
            restore_start = time.monotonic()
            tool(env, directory, "restore-db", "razorrecon_migrator", "DB_MIGRATION_PASSWORD",
                 "bash", "/ops/restore.sh", "/work/financial.gpg")
            tool(env, directory, "restore-db", "razorrecon_migrator", "DB_MIGRATION_PASSWORD",
                 "psql", "-X", "-f", "/ops/grants.sql")
            docker(*COMPOSE, "run", "--rm", "verify", "python", "/verification/restore_check.py", env=env)
            print(f"Restore and fingerprint verification took {time.monotonic() - restore_start:.1f}s "
                  "for this disposable fixture.", flush=True)
            if env.get("PRIVATE_BROWSER_CHECKS") == "1":
                verify_browser(env)
        finally:
            docker("stop", RESTORE, capture=True, check=False)
            docker(*COMPOSE, "down", "--volumes", env=env)


if __name__ == "__main__":
    main()
