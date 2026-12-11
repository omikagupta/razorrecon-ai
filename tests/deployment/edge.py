import hashlib
import os
import re
import resource
import secrets
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

ORIGIN = "https://razorrecon.test:8443"
TLS = ssl.create_default_context(cafile="/tls/ca.crt")
account_email = f"{uuid4()}@example.org"
password = "synthetic deployment verification password"
admin = create_engine(os.environ["VERIFY_MIGRATION_DSN"], hide_parameters=True)
account_engine = create_engine(os.environ["VERIFY_ACCOUNT_DSN"], hide_parameters=True)
finance = create_engine(os.environ["VERIFY_FINANCE_DSN"], pool_size=1, max_overflow=0, hide_parameters=True)
cookie_name = "__Host-razorrecon_session"


def post(client, path, payload, status, origin=ORIGIN):
    # Normal sequential actions stay below the single-edge burst limit.
    time.sleep(0.55)
    response = client.post(f"/api/v1/accounts/{path}", json=payload, headers={"Origin": origin})
    assert response.status_code == status, (path, response.status_code)
    return response


def receive(path, consumed):
    with httpx.Client(base_url="http://smtp-capture:8025", timeout=3) as capture:
        for _ in range(25):
            response = capture.get("/api/v1/messages")
            response.raise_for_status()
            for metadata in response.json()["messages"]:
                if metadata["ID"] in consumed:
                    continue
                message = capture.get(f"/api/v1/message/{metadata['ID']}")
                message.raise_for_status()
                match = re.search(rf"/{path}#token=([A-Za-z0-9_-]{{43}})", message.json()["Text"])
                if match:
                    consumed.add(metadata["ID"])
                    return match.group(1)
            time.sleep(0.25)
    raise AssertionError(f"SMTP capture did not receive a {path} message")


def assert_denied(engine, sql):
    with engine.begin() as connection:
        try:
            connection.execute(text(sql))
        except DBAPIError as error:
            assert error.orig.pgcode == "42501"
            return
        raise AssertionError("Privileged statement unexpectedly succeeded")


def seed_and_check_rls(client, organization):
    foreign = uuid4()
    with admin.begin() as db:
        db.execute(text("INSERT INTO organizations (id, name) VALUES (:org, 'Foreign')"), {"org": foreign})
        for owner, label in ((organization, "Own"), (foreign, "Foreign")):
            db.execute(text("""
                INSERT INTO merchants (organization_id, merchant_id, name, created_at)
                VALUES (:org, 'OVERLAPPING', :label, CURRENT_TIMESTAMP)
            """), {"org": owner, "label": label})
            db.execute(text("""
                INSERT INTO orders (organization_id, order_id, merchant_id, amount, currency, status, created_at)
                VALUES (:org, 'ORDER', 'OVERLAPPING', 100.00, 'INR', 'PAID', CURRENT_TIMESTAMP)
            """), {"org": owner})
            db.execute(text("""
                INSERT INTO payments (organization_id, payment_id, order_id, merchant_id, amount, tax_amount,
                                      currency, status, payment_timestamp)
                VALUES (:org, 'PAYMENT', 'ORDER', 'OVERLAPPING', 100.00, 0.00, 'INR', 'CAPTURED', CURRENT_TIMESTAMP)
            """), {"org": owner})
    run = client.post("/api/v1/reconciliation-runs", headers={"Origin": ORIGIN, "Idempotency-Key": "edge-smoke"})
    assert run.status_code == 200, run.status_code
    assert run.json()["run"]["total_records"] == 1
    assert_denied(account_engine, "SET ROLE razorrecon_workspace")
    assert_denied(account_engine, "SELECT id FROM merchants")
    assert_denied(account_engine, "SELECT user_id FROM organization_memberships")
    assert_denied(account_engine, "SELECT token_hash FROM organization_invitations")
    assert_denied(finance, "SELECT subject_id FROM organization_events")
    assert_denied(finance, "SET ROLE razorrecon_migrator")
    assert_denied(finance, "SET ROLE razorrecon_account")
    assert_denied(finance, "SELECT token_hash FROM account_sessions")
    assert_denied(finance, "SELECT id FROM merchants")
    token = hashlib.sha256(client.cookies[cookie_name].encode()).hexdigest()
    with finance.connect() as scoped:
        pid = scoped.execute(text("SELECT pg_backend_pid()")).scalar_one()
        scoped.execute(text("SET LOCAL ROLE razorrecon_workspace"))
        scoped.execute(text("SELECT set_config('razorrecon.organization_id', :org, true)"), {"org": str(organization)})
        assert scoped.execute(text("SELECT count(*) FROM merchants")).scalar_one() == 0
        scoped.execute(text("SELECT set_config('razorrecon.session_digest', :digest, true)"), {"digest": token})
        assert scoped.execute(text("SELECT name FROM merchants")).scalars().all() == ["Own"]
        scoped.execute(text("SELECT set_config('razorrecon.organization_id', :org, true)"), {"org": str(foreign)})
        assert scoped.execute(text("SELECT count(*) FROM merchants")).scalar_one() == 0
        scoped.rollback()
    with finance.begin() as reused:
        assert reused.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid
        assert reused.execute(text("SELECT current_user")).scalar_one() == "razorrecon_finance"
        reused.execute(text("SET LOCAL ROLE razorrecon_workspace"))
        assert reused.execute(text("SELECT count(*) FROM merchants")).scalar_one() == 0
        reused.execute(text("SET LOCAL row_security=off"))
        try:
            reused.execute(text("SELECT name FROM merchants"))
        except DBAPIError as error:
            assert error.orig.pgcode == "42501"
        else:
            raise AssertionError("row_security=off did not fail closed")
    with finance.connect() as scoped:
        scoped.execute(text("SET LOCAL ROLE razorrecon_workspace"))
        scoped.execute(text("RESET ROLE"))
        assert scoped.execute(text("SELECT current_user")).scalar_one() == "razorrecon_finance"
    with finance.begin() as scoped:
        scoped.execute(text("SET LOCAL ROLE razorrecon_workspace"))
        scoped.execute(text("SELECT set_config('razorrecon.session_digest', :digest, true)"), {"digest": token})
    with finance.begin() as reused:
        assert reused.execute(text("SELECT current_user")).scalar_one() == "razorrecon_finance"
        assert not reused.execute(text("SELECT current_setting('razorrecon.session_digest', true)")).scalar_one()
    print("PASS: runtime login grants, session-bound PostgreSQL RLS, direct role bypass, rollback and connection reuse")


def run():
    captured = set()
    with httpx.Client(base_url=ORIGIN, verify=TLS, timeout=6) as edge:
        redirect = httpx.get("http://razorrecon.test:8080/login", follow_redirects=False)
        assert redirect.status_code == 308 and redirect.headers["Location"] == f"{ORIGIN}/login"
        assert edge.get("/login").headers["strict-transport-security"]
        assert edge.get("/internal/metrics").status_code == 404
        assert edge.get("/api/v1/health/ready").status_code == 200
        assert edge.get("/api/v1/dashboard/summary").status_code == 401
        post(edge, "register", {"email": account_email}, 403, "https://other.example.org")
        generic = post(edge, "register", {"email": account_email}, 202).json()
        verification = receive("verify-email", captured)
        post(edge, "verify-email", {"token": verification, "password": password}, 204)
        post(edge, "verify-email", {"token": verification, "password": password}, 400)
        login = post(edge, "login", {"email": account_email, "password": password}, 204)
        cookie = login.headers["Set-Cookie"]
        assert cookie.startswith(cookie_name + "=")
        assert all(attr in cookie for attr in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"))
        assert "Domain=" not in cookie
        session = edge.get("/api/v1/accounts/session")
        assert session.status_code == 200
        organization = session.json()["organization_id"]
        assert edge.get("/api/v1/dashboard/summary").status_code == 200
        seed_and_check_rls(edge, organization)
        assert post(edge, "register", {"email": account_email}, 202).json() == generic
        unknown = post(edge, "forgot-password", {"email": f"{uuid4()}@example.org"}, 202).json()
        assert post(edge, "forgot-password", {"email": account_email}, 202).json() == unknown
        expired = receive("reset-password", captured)
        with admin.begin() as db:
            db.execute(text("UPDATE account_challenges SET expires_at = CURRENT_TIMESTAMP "
                            "WHERE token_hash = :digest"), {"digest": hashlib.sha256(expired.encode()).digest()})
        post(edge, "reset-password", {"token": expired, "password": password + " new"}, 400)
        post(edge, "forgot-password", {"email": account_email}, 202)
        recovery = receive("reset-password", captured)
        post(edge, "reset-password", {"token": recovery, "password": password + " new"}, 204)
        assert edge.get("/api/v1/accounts/session").status_code == 401
        assert edge.get("/api/v1/imports").status_code == 401
        post(edge, "reset-password", {"token": recovery, "password": password + " new"}, 400)
        post(edge, "login", {"email": account_email, "password": password + " new"}, 204)
        print("PASS: HTTPS redirect and cookies, Origin enforcement, TLS SMTP capture, expiry, replay and revocation")

        oversized = edge.post("/api/v1/accounts/login", content=b"x" * 17000, headers={"Origin": ORIGIN})
        assert oversized.status_code == 413
        verify_investigation(edge, organization)
        verify_import(edge, organization)
        verify_invitation(edge, organization, captured)

    def burst(i):
        with httpx.Client(base_url=ORIGIN, verify=TLS, timeout=12) as client:
            action = "login" if i % 2 else "register"
            payload = {"email": f"{uuid4()}@example.org"}
            if action == "login":
                payload["password"] = secrets.token_urlsafe(16)
            return action, client.post(
                f"/api/v1/accounts/{action}", json=payload,
                headers={"Origin": ORIGIN, "X-Forwarded-For": f"192.0.2.{i+1}", "Forwarded": "for=203.0.113.2"},
            ).status_code

    with ThreadPoolExecutor(max_workers=12) as pool:
        statuses = list(pool.map(burst, range(24)))
    assert ("login", 429) in statuses and ("register", 429) in statuses, statuses
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect(("razorrecon.test", 8443))
        client_ip = route.getsockname()[0]
    with admin.connect() as db:
        real = hashlib.sha256(f"login:address:{client_ip}".encode()).digest()
        spoofed = hashlib.sha256(b"login:address:192.0.2.2").digest()
        assert db.execute(text("SELECT count(*) FROM account_attempt_windows WHERE subject_hash = :hash"),
                          {"hash": real}).scalar_one() > 0
        assert db.execute(text("SELECT count(*) FROM account_attempt_windows WHERE subject_hash = :hash"),
                          {"hash": spoofed}).scalar_one() == 0
    assert "razorrecon_http_requests_total" in httpx.get("http://backend:8000/internal/metrics").text
    print("PASS: 16 KiB body limit, concurrent registration/login throttling, trusted edge IP and private metrics")


def verify_investigation(edge, organization):
    run = edge.post("/api/v1/reconciliation-runs", headers={"Origin": ORIGIN, "Idempotency-Key": "edge-smoke"})
    assert run.status_code == 200, run.text
    queue = edge.get("/api/v1/exceptions?page_size=1").json()
    path = "/api/v1/exceptions/" + queue["exceptions"][0]["exception_id"]
    start = time.perf_counter()
    assert edge.get(path).json()["evidence_package"]["run_id"] == run.json()["run"]["run_id"]
    detail_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    first = edge.post(path + "/investigate", headers={"Origin": ORIGIN})
    elapsed = (time.perf_counter() - start) * 1000
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["investigation_mode"] == "DETERMINISTIC_FALLBACK"
    assert result["context"]["evidence_package"]["run_id"] == run.json()["run"]["run_id"]
    assert result["verified_actor_id"] == edge.get("/api/v1/accounts/session").json()["id"]
    retry = edge.post(path + "/investigate", headers={"Origin": ORIGIN})
    assert retry.json()["investigation_id"] == result["investigation_id"]
    print(f"PASS: deterministic investigation with linked run and verified actor in {elapsed:.1f} ms, replay preserved the record")
    with admin.begin() as db:
        db.execute(text("""
            INSERT INTO payments (organization_id,payment_id,order_id,merchant_id,amount,tax_amount,currency,status,payment_timestamp)
            SELECT :org,'SYNTHETIC-CAPACITY-'||n,'ORDER','OVERLAPPING',2.50,0,'INR','CAPTURED','2025-12-01'
            FROM generate_series(1,24) n
        """), {"org": organization})
    start = time.perf_counter()
    cohort = edge.post("/api/v1/reconciliation-runs", headers={"Origin": ORIGIN, "Idempotency-Key": "capacity-25"}, timeout=25)
    reconcile_ms = (time.perf_counter() - start) * 1000
    assert cohort.status_code == 200 and cohort.json()["run"]["total_records"] == 25, cohort.status_code
    start = time.perf_counter()
    search = edge.get("/api/v1/exceptions?q=SYNTHETIC-CAPACITY&page_size=10&page=2")
    search_ms = (time.perf_counter() - start) * 1000
    assert search.status_code == 200 and search.json()["total"] == 24 and len(search.json()["exceptions"]) == 10
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as workers:
        responses = list(workers.map(lambda _: edge.post(path + "/investigate", headers={
            "Origin": ORIGIN, "Idempotency-Key": "capacity-concurrent",
        }), range(2)))
    concurrent_ms = (time.perf_counter() - started) * 1000
    successes = {r.json()["investigation_id"] for r in responses if r.status_code == 200}
    assert len(successes) == 1 and all(r.status_code in {200, 409} for r in responses)
    print(f"CAPACITY: evidence detail {detail_ms:.1f} ms; reconciliation 25 rows {reconcile_ms:.1f} ms "
          f"({25000/reconcile_ms:.1f} rows/s); exception page 2 {search_ms:.1f} ms; "
          f"2 concurrent requests {concurrent_ms:.1f} ms ({sorted(r.status_code for r in responses)}); "
          f"verifier peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} KiB")


def verify_invitation(owner, organization, captured):
    email = f"invite-{uuid4()}@example.org"
    headers = {"Origin": ORIGIN}
    base = "/api/v1/organizations"
    invite = owner.post(base + "/invitations", json={"email": email, "role": "auditor"}, headers=headers)
    assert invite.status_code == 202, (invite.status_code, invite.text)
    invitation = receive("accept-invitation", captured)
    with httpx.Client(base_url=ORIGIN, verify=TLS, timeout=8) as recipient:
        post(recipient, "register", {"email": email}, 202)
        verification = receive("verify-email", captured)
        post(recipient, "verify-email", {"token": verification, "password": password}, 204)
        post(recipient, "login", {"email": email, "password": password}, 204)
        personal = recipient.get("/api/v1/accounts/session").json()["organization_id"]
        assert personal != organization
        started = time.perf_counter()
        result = recipient.post(base + "/invitations/accept", json={"token": invitation}, headers=headers)
        accept_ms = (time.perf_counter() - started) * 1000
        assert result.status_code == 200 and result.json()["organization_id"] == organization
        assert recipient.post(base + "/invitations/accept", json={"token": invitation}, headers=headers).status_code == 400
        listed = recipient.get(base).json()
        assert {item["id"] for item in listed["items"]} == {personal, organization}
        old = recipient.cookies.get(cookie_name)
        started = time.perf_counter()
        switched = recipient.post(base + "/switch", json={"organization_id": organization}, headers=headers)
        switch_ms = (time.perf_counter() - started) * 1000
        assert switched.status_code == 204 and recipient.cookies.get(cookie_name) != old
        assert recipient.get("/api/v1/accounts/session").json()["role"] == "auditor"
        assert recipient.get("/api/v1/transactions", headers={"X-Maritime-Workspace": personal}).status_code == 409
        assert recipient.get("/api/v1/transactions?q=benchmark-pay").json()["items"]
        assert recipient.get("/api/v1/accounts/session", headers={"Cookie": f"{cookie_name}={old}"}).status_code == 401
    print(f"PASS: captured invitation, new account verification, replay rejection and rotated workspace session; "
          f"accept {accept_ms:.1f} ms, switch {switch_ms:.1f} ms over private HTTPS")


def verify_import(edge, organization):
    header = "payment_id,order_id,merchant_id,merchant_name,order_amount,order_status,amount,currency,status,payment_timestamp"
    lines = [f"benchmark-pay-{i},benchmark-order-{i},benchmark-merchant,Synthetic benchmark,100.00,PAID,"
             "100.00,INR,CAPTURED,2026-01-01T12:00:00Z" for i in range(240)]
    payload = ("\n".join([header, *lines]) + "\n").encode()
    assert 16 * 1024 < len(payload) < 128 * 1024
    headers = {"Origin": ORIGIN, "Content-Type": "text/csv"}
    endpoint = "/api/v1/imports/preview/payments"
    assert edge.post(endpoint, content=b"x" * (128 * 1024 + 1), headers=headers).status_code == 413
    start = time.perf_counter()
    preview = edge.post(endpoint, content=payload, headers=headers)
    preview_ms = (time.perf_counter() - start) * 1000
    assert preview.status_code == 200 and preview.json()["status"] == "ready", preview.text
    start = time.perf_counter()
    committed = edge.post(f"/api/v1/imports/{preview.json()['id']}/confirm", headers=headers)
    commit_ms = (time.perf_counter() - start) * 1000
    assert committed.status_code == 200 and committed.json()["status"] == "committed", committed.text
    start = time.perf_counter()
    query = edge.get("/api/v1/transactions?q=benchmark-pay&currency=INR")
    query_ms = (time.perf_counter() - start) * 1000
    assert query.status_code == 200 and len(query.json()["items"]) == 20 and query.json()["has_next"]
    tax = edge.post("/api/v1/imports/preview/taxes", content=b"payment_id,amount\nbenchmark-pay-0,0.25\n", headers=headers)
    assert tax.status_code == 200 and tax.json()["status"] == "ready", tax.text
    saved_tax = edge.post(f"/api/v1/imports/{tax.json()['id']}/confirm", headers=headers)
    assert saved_tax.status_code == 200 and saved_tax.json()["status"] == "committed", saved_tax.text
    start = time.perf_counter()
    report = edge.get("/api/v1/reports?start=2026-01-01&end=2026-01-01&currency=INR")
    report_ms = (time.perf_counter() - start) * 1000
    assert report.status_code == 200, report.text
    assert report.json()["categories"]["unreconciled"] == 240
    start = time.perf_counter()
    exported = edge.post("/api/v1/reports/export/transactions?start=2026-01-01&end=2026-01-01&currency=INR",
                         headers={"Origin": ORIGIN})
    export_ms = (time.perf_counter() - start) * 1000
    assert exported.status_code == 200 and len(exported.text.splitlines()) == 241
    events = edge.get("/api/v1/audit?action=REPORT_EXPORT")
    assert events.status_code == 200 and events.json()["items"][0]["record_count"] == 240, events.text
    print(f"PASS: 240-payment HTTPS report {report_ms:.1f} ms; CSV {len(exported.content)} bytes in {export_ms:.1f} ms")
    with admin.connect() as db:
        plan = db.execute(text("""
            EXPLAIN (ANALYZE, FORMAT JSON) SELECT payment_id FROM payments
            WHERE organization_id=:org AND currency='INR' AND starts_with(lower(payment_id),'benchmark-pay')
            ORDER BY payment_timestamp DESC,id DESC LIMIT 21
        """), {"org": organization}).scalar_one()[0]
        index = plan["Plan"]["Plans"][0].get("Index Name", plan["Plan"]["Plans"][0]["Node Type"])
    print(f"PASS: HTTPS CSV {len(payload)} bytes, 240 rows, preview {preview_ms:.1f} ms, "
          f"commit {commit_ms:.1f} ms ({240000 / commit_ms:.0f} rows/s), query {query_ms:.1f} ms, plan {index}")


if __name__ == "__main__":
    run()
