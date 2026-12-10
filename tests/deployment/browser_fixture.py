"""Seed only the disposable browser test organization's synthetic ledger."""

import os
from uuid import uuid4

from argon2 import PasswordHasher
from sqlalchemy import create_engine, text

organization, user = uuid4(), uuid4()
engine = create_engine(os.environ["VERIFY_MIGRATION_DSN"], hide_parameters=True)
with engine.begin() as db:
    ids = {"organization": organization, "user": user}
    db.execute(text("INSERT INTO organizations (id, name) VALUES (:organization, 'Browser synthetic fixture')"), ids)
    db.execute(text("""
        INSERT INTO account_users (id, email, password_hash, verified_at)
        VALUES (:user, :email, :password, CURRENT_TIMESTAMP)
    """), {**ids, "email": os.environ["BROWSER_FIXTURE_EMAIL"],
           "password": PasswordHasher().hash(os.environ["BROWSER_FIXTURE_PASSWORD"])})
    db.execute(text("""
        INSERT INTO organization_memberships (organization_id, user_id, role)
        VALUES (:organization, :user, 'owner')
    """), ids)
    db.execute(text("""
        INSERT INTO merchants (organization_id, merchant_id, name, created_at)
        VALUES (:organization, 'MERCHANT-BROWSER', 'Synthetic shop', CURRENT_TIMESTAMP)
    """), ids)
    db.execute(text("""
        INSERT INTO orders (organization_id, order_id, merchant_id, amount, currency, status, created_at)
        VALUES (:organization, 'ORDER-BROWSER', 'MERCHANT-BROWSER', 100.00, 'INR', 'PAID', CURRENT_TIMESTAMP)
    """), ids)
    db.execute(text("""
        INSERT INTO payments (organization_id, payment_id, order_id, merchant_id, amount, tax_amount,
                              currency, status, payment_timestamp)
        VALUES (:organization, 'PAY-BROWSER', 'ORDER-BROWSER', 'MERCHANT-BROWSER',
                100.00, 0.00, 'INR', 'CAPTURED', CURRENT_TIMESTAMP)
    """), ids)
