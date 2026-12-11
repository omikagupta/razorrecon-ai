"""Probe the hosted container through its edge from inside an isolated fixture."""

import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg2
from sqlalchemy.engine import make_url


def request(path, *, host="fixture.onrender.com", data=None, **headers):
    try:
        with urlopen(Request("http://127.0.0.1:10000" + path, data=data,
                             headers={"Host": host, **headers}), timeout=3) as response:
            return response.status, response.read(), response.headers
    except HTTPError as response:
        return response.code, response.read(), response.headers


for _ in range(20):
    try:
        if request("/api/v1/health/ready")[0] == 200:
            break
    except URLError:
        pass
    time.sleep(1)
else:
    raise RuntimeError("Hosted image did not become ready.")

code, html, headers = request("/app/exceptions")
assert code == 200 and b'<div id="root">' in html
assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
assert request("/", host="wrong.example.org")[0] == 421
assert request("/internal/metrics")[0] == 404
assert request("/api/v1/accounts/session")[0] == 401
assert request("/api/v1/accounts/login", data=b"{}", Origin="https://foreign.example.org",
               **{"Content-Type": "application/json", "X-Forwarded-For": "203.0.113.10"})[0] == 403
assert request("/api/v1/accounts/login", data=b" " * 17000,
               Origin="https://fixture.onrender.com")[0] == 413
assert request("/api/v1/imports/preview/payments", data=b" " * 132000)[0] == 413
assert json.loads(request("/api/v1/health/ready")[1])["status"] == "ready"
for key in ("DATABASE_URL", "WORKSPACE_DATABASE_URL"):
    url = make_url(os.environ[key])
    options = url.translate_connect_args(username="user", database="dbname") | dict(url.query)
    with psycopg2.connect(**options) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
        assert cursor.fetchone() == (True,)
    connection.close()

# Both aliases resolve to the same isolated PostgreSQL container. The second
# alias is absent from its server certificate and must fail verification.
try:
    psycopg2.connect(**(options | {"host": "restore-db"})).close()
except psycopg2.OperationalError as error:
    assert "does not match host name" in str(error)
else:
    raise AssertionError("TLS connection accepted an unverified server hostname.")
print("PASS: both restricted logins used TLS and rejected the mismatched database hostname")
print("PASS: hosted image deep link, readiness, host, CSP, private metrics, authentication, Origin and body limits")
