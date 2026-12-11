"""Start the single Render process group, without running database migrations."""

import ipaddress
import os
import re
import signal
import subprocess
import time
from pathlib import Path

from sqlalchemy.engine import make_url


EDGE = Path("/app/edge")
HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com")
CA_FILE = "/etc/ssl/certs/ca-certificates.crt"


def deployment_config(env):
    domain = env.get("RENDER_EXTERNAL_HOSTNAME", "")
    port = int(env.get("PORT", "10000"))
    if not HOST.fullmatch(domain) or not 1024 <= port <= 65535 or port == 8000:
        raise ValueError("Invalid hosted hostname or ingress port.")
    if any(env.get(key) != f"https://{domain}" for key in ("ACCOUNT_ORIGIN", "CORS_ORIGINS")):
        raise ValueError("Set both origins to the exact hosted HTTPS URL.")
    ranges = [ipaddress.ip_network(item.strip()) for item in env.get("TRUSTED_INGRESS_CIDRS", "").split(",")
              if item.strip()]
    if len(ranges) > 32 or any(net.prefixlen == 0 for net in ranges):
        raise ValueError("Invalid trusted ingress network list.")
    return domain, port, ranges


def validate_database(env):
    endpoints = set()
    for key, role in (("DATABASE_URL", "razorrecon_account"), ("WORKSPACE_DATABASE_URL", "razorrecon_finance")):
        url = make_url(env[key])
        if (url.drivername != "postgresql+psycopg2" or url.username != role or not url.password
                or not url.host or not url.host.endswith(".neon.tech") or "-pooler" in url.host
                or set(url.query) != {"sslmode", "sslrootcert"} or url.query["sslmode"] != "verify-full"
                or url.query["sslrootcert"] != CA_FILE):
            raise ValueError("Use certificate-verified direct Neon DSNs with separate runtime roles.")
        endpoints.add((url.host, url.port or 5432, url.database))
    if len(endpoints) != 1:
        raise ValueError("Both runtime roles must access the same database.")


def render(source, domain, port, ranges):
    start = source.index("    server {")
    tls_server = source.index("    server {", start + 1)
    config = source[:start] + source[tls_server:]
    trust = ""
    if ranges:
        trust = "    real_ip_header X-Forwarded-For;\n" + "".join(f"    set_real_ip_from {net};\n" for net in ranges)
    config = config.replace("    server {", trust + "    server {", 1)
    config = re.sub(r"^        ssl_.*\n", "", config, flags=re.MULTILINE)
    config = config.replace("8443 ssl", str(port)).replace("razorrecon.test", domain)
    config = config.replace("/etc/nginx/private-proxy.conf", "/tmp/upstream.conf")
    config = config.replace("    limit_conn_status", "    limit_conn_zone $server_name zone=account_work:1m;\n"
                            "    limit_conn_zone $server_name zone=recon_work:1m;\n    limit_conn_status")
    config = config.replace("        location ^~ /api/v1/accounts/ {",
                            "        location ^~ /api/v1/accounts/ {\n"
                            "            limit_conn connections 15;\n            limit_conn account_work 2;")
    return config.replace("        location ~ ^/api/v1",
                          "        location = /api/v1/reconciliation-runs {\n"
                          "            limit_conn connections 15;\n            limit_conn recon_work 1;\n"
                          "            include /tmp/upstream.conf;\n        }\n        location ~ ^/api/v1")


def serve():
    env = {**os.environ, "APP_ENV": "production", "LLM_PROVIDER": "none", "GEMINI_API_KEY": "",
           "INVESTIGATION_EXTERNAL_ORGANIZATION": "", "ENABLE_SYNTHETIC_DEMO_API": "false"}
    try:
        domain, port, ranges = deployment_config(env)
        validate_database(env)
    except Exception:
        raise SystemExit("Invalid hosted configuration. Check the zero-cost deployment guide.") from None
    if (env.get("ACCOUNT_SMTP_SECURITY") != "starttls" or env.get("ACCOUNT_SMTP_PORT") != "2525"
            or not all(env.get(key) for key in ("ACCOUNT_SMTP_HOST", "ACCOUNT_SMTP_FROM",
                                              "ACCOUNT_SMTP_USER", "ACCOUNT_SMTP_PASSWORD"))):
        raise SystemExit("Configure authenticated STARTTLS SMTP on port 2525.")
    (Path("/tmp") / "upstream.conf").write_text((EDGE / "proxy.conf").read_text().replace(
        "http://backend:8000", "http://127.0.0.1:8000"))
    config = Path("/tmp/nginx-render.conf")
    config.write_text(render((EDGE / "nginx.conf").read_text(), domain, port, ranges))
    subprocess.run(["nginx", "-t", "-c", str(config)], check=True)
    api = subprocess.Popen(["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000",
                            "--forwarded-allow-ips", "127.0.0.1", "--no-access-log",
                            "--limit-concurrency", "24", "--timeout-graceful-shutdown", "20"], env=env)
    edge = subprocess.Popen(["nginx", "-c", str(config), "-g", "daemon off;"])
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        while not stopped and api.poll() is None and edge.poll() is None:
            time.sleep(0.2)
    finally:
        for process, sig in ((edge, signal.SIGQUIT), (api, signal.SIGTERM)):
            if process.poll() is None:
                process.send_signal(sig)
        deadline = time.monotonic() + 25
        for process in (edge, api):
            try:
                process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return 0 if stopped else 1


if __name__ == "__main__":
    raise SystemExit(serve())
