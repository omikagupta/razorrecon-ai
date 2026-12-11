"""Seed disposable browser-test users and overlapping synthetic ledgers."""

import os
from uuid import uuid4

from argon2 import PasswordHasher
from sqlalchemy import create_engine, text

password_hash = PasswordHasher().hash(os.environ["BROWSER_FIXTURE_PASSWORD"])
engine = create_engine(os.environ["VERIFY_MIGRATION_DSN"], hide_parameters=True)


def account(db, organization, email, role):
    user = uuid4()
    db.execute(text("""
        INSERT INTO account_users (id, email, password_hash, verified_at)
        VALUES (:user, :email, :password, CURRENT_TIMESTAMP)
    """), {"user": user, "email": email, "password": password_hash})
    db.execute(text("""
        INSERT INTO organization_memberships (organization_id, user_id, role)
        VALUES (:organization, :user, :role)
    """), {"organization": organization, "user": user, "role": role})


def ledger(db, organization, amount, name):
    values = {"organization": organization, "amount": amount, "name": name}
    db.execute(text("INSERT INTO organizations (id, name) VALUES (:organization, :name)"), values)
    db.execute(text("""
        INSERT INTO merchants (organization_id, merchant_id, name, created_at)
        VALUES (:organization, 'MERCHANT-BROWSER', 'Synthetic shop', CURRENT_TIMESTAMP)
    """), values)
    db.execute(text("""
        INSERT INTO orders (organization_id, order_id, merchant_id, amount, currency, status, created_at)
        VALUES (:organization, 'ORDER-BROWSER', 'MERCHANT-BROWSER', :amount, 'INR', 'PAID', CURRENT_TIMESTAMP)
    """), values)
    db.execute(text("""
        INSERT INTO payments (organization_id, payment_id, order_id, merchant_id, amount, tax_amount,
                              currency, status, payment_timestamp)
        VALUES (:organization, 'PAY-BROWSER', 'ORDER-BROWSER', 'MERCHANT-BROWSER',
                :amount, 2.37, 'INR', 'CAPTURED', CURRENT_TIMESTAMP)
    """), values)
    db.execute(text("""
        INSERT INTO fees (organization_id, fee_id, payment_id, fee_type, amount, created_at)
        VALUES (:organization, 'FEE-BROWSER', 'PAY-BROWSER', 'PROCESSING', 3.20, CURRENT_TIMESTAMP)
    """), values)
    db.execute(text("""
        INSERT INTO refunds (organization_id, refund_id, payment_id, order_id, amount, status, refund_timestamp)
        VALUES (:organization, 'REFUND-BROWSER', 'PAY-BROWSER', 'ORDER-BROWSER', 7.60, 'PROCESSED', CURRENT_TIMESTAMP)
    """), values)
    db.execute(text("""
        INSERT INTO adjustments (organization_id, adjustment_id, payment_id, adjustment_type, amount, created_at)
        VALUES (:organization, 'ADJ-BROWSER', 'PAY-BROWSER', 'CORRECTION', -0.40, CURRENT_TIMESTAMP)
    """), values)


with engine.begin() as db:
    first, second = sorted((uuid4(), uuid4()))
    ledger(db, first, "100.00", "Synthetic North")
    ledger(db, second, "975.21", "Synthetic South")
    account(db, first, os.environ["BROWSER_FIXTURE_EMAIL"], "owner")
    for role in ("admin", "analyst", "reviewer", "auditor"):
        account(db, first, f"{role}-browser-fixture@example.org", role)
    account(db, second, "other-owner-browser-fixture@example.org", "owner")
    db.execute(text("""
        INSERT INTO organization_memberships(organization_id,user_id,role)
        SELECT :organization,id,'auditor' FROM account_users WHERE email=:email
    """), {"organization": second, "email": os.environ["BROWSER_FIXTURE_EMAIL"]})
