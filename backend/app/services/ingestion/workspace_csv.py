"""Bounded, append-only CSV imports for verified workspaces."""

import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import insert, select, text

from app.models.financial import Adjustment, Fee, Merchant, Order, Payment, Refund, Settlement

MAX_BYTES = 128 * 1024
MAX_ROWS = 500
MAX_PREVIEWS_PER_HOUR = 20
CURRENCIES = frozenset("AUD CAD CHF EUR GBP HKD INR JPY NZD SGD USD".split())
SCHEMAS = {
    "payments": "payment_id order_id merchant_id merchant_name order_amount order_status amount currency status payment_timestamp",
    "settlements": "settlement_id payment_id merchant_id amount currency settlement_timestamp",
    "refunds": "refund_id payment_id order_id amount status refund_timestamp",
    "fees": "fee_id payment_id fee_type amount created_at",
    "taxes": "payment_id amount",
    "adjustments": "adjustment_id payment_id adjustment_type amount created_at",
}
MODELS = {"payments": Payment, "settlements": Settlement, "refunds": Refund, "fees": Fee, "adjustments": Adjustment}
KEYS = {kind: fields.split()[0] for kind, fields in SCHEMAS.items()}
TIMESTAMPS = {"created_at", "payment_timestamp", "settlement_timestamp", "refund_timestamp"}
SAMPLES = {
    "payments": "sample-pay,sample-order,sample-merchant,Sample Merchant,100.00,PAID,100.00,INR,CAPTURED,2026-01-01T12:00:00Z",
    "settlements": "sample-settlement,sample-pay,sample-merchant,96.00,INR,2026-01-02T12:00:00Z",
    "refunds": "sample-refund,sample-pay,sample-order,1.00,PROCESSED,2026-01-01T13:00:00Z",
    "fees": "sample-fee,sample-pay,PROCESSING,2.00,2026-01-01T12:00:00Z",
    "taxes": "sample-pay,0.50",
    "adjustments": "sample-adjustment,sample-pay,CORRECTION,-1.00,2026-01-01T12:00:00Z",
}


class PreviewLimitReached(Exception):
    pass


def template(kind):
    return SCHEMAS[kind].replace(" ", ",") + "\n" + SAMPLES[kind] + "\n"


def parse_field(kind, field, value, row):
    if not value or value != value.strip() or any(ord(char) < 32 for char in value):
        raise ValueError(f"{field} is empty or contains invalid whitespace.")
    if field in {"amount", "order_amount"}:
        if not re.fullmatch(r"-?[0-9]{1,16}(?:\.[0-9]{1,2})?", value):
            raise ValueError(f"{field} must be a decimal with at most two fractional digits.")
        amount = Decimal(value)
        if amount < 0 and kind != "adjustments":
            raise ValueError(f"{field} cannot be negative.")
        if row.get("currency") == "JPY" and amount != amount.to_integral_value():
            raise ValueError(f"{field} must be a whole amount for JPY.")
        return format(amount, ".2f")
    if field in TIMESTAMPS:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value):
            raise ValueError(f"{field} requires an ISO 8601 timestamp with timezone.")
        try:
            return datetime.fromisoformat(value).astimezone(UTC).replace(tzinfo=None).isoformat()
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"{field} is not a valid calendar timestamp.") from exc
    if field == "currency":
        if value not in CURRENCIES:
            raise ValueError("Currency is unsupported. Use a documented uppercase currency code.")
    elif field.endswith("_id"):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,49}", value):
            raise ValueError(f"{field} requires 1–50 letters, digits, dots, underscores or hyphens.")
    elif field == "merchant_name":
        if len(value) > 120:
            raise ValueError("Merchant name exceeds 120 characters.")
    elif not re.fullmatch(r"[A-Z][A-Z0-9_]{0,29}", value):
        raise ValueError(f"{field} requires an uppercase code of up to 30 characters.")
    return value


def parse_csv(kind, raw):
    fields = SCHEMAS[kind].split()
    records, errors = [], []
    seen = set()
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if next(reader, None) != fields:
            return [], [{"row": 1, "message": "Use the exact column names and order in the template."}]
        for number, values in enumerate(reader, 2):
            if number > MAX_ROWS + 1:
                return [], [{"row": number, "message": f"A file can contain at most {MAX_ROWS} records."}]
            try:
                if len(values) != len(fields):
                    raise ValueError("The row has an unexpected number of columns.")
                raw_row = dict(zip(fields, values))
                row = {field: parse_field(kind, field, value, raw_row) for field, value in raw_row.items()}
                key = row[KEYS[kind]]
                if key in seen:
                    raise ValueError("Duplicate business identifier in this file.")
                seen.add(key)
                records.append({"row": number, "data": row})
            except ValueError as exc:
                errors.append({"row": number, "message": str(exc)})
    except (UnicodeError, csv.Error):
        return [], [{"row": None, "message": "The upload is malformed or is not valid UTF-8 CSV."}]
    if not records and not errors:
        errors.append({"row": None, "message": "The file contains no records."})
    return records, errors


def indexed(db, model, field, keys):
    return {getattr(record, field): record for record in db.scalars(
        select(model).where(getattr(model, field).in_(keys))
    )}


def validate(db, kind, records):
    rows = [record["data"] for record in records]
    key = KEYS[kind]
    existing = indexed(db, MODELS[kind], key, [row[key] for row in rows]) if kind != "taxes" else {
        row.payment_id for row in db.execute(text("SELECT payment_id FROM payment_taxes WHERE payment_id = ANY(:ids)"),
                                            {"ids": [row[key] for row in rows]})
    }
    payments = indexed(db, Payment, "payment_id", [row["payment_id"] for row in rows]) if kind != "payments" else {}
    merchants = indexed(db, Merchant, "merchant_id", [row["merchant_id"] for row in rows]) if kind == "payments" else {}
    orders = indexed(db, Order, "order_id", [row["order_id"] for row in rows]) if kind == "payments" else {}
    merchant_data = {key: record.name for key, record in merchants.items()}
    order_data = {key: (record.merchant_id, record.amount, record.currency, record.status) for key, record in orders.items()}
    errors = []
    for record in records:
        row = record["data"]
        issue = None
        if row[key] in existing:
            issue = "Business identifier already exists. Existing records are immutable."
        elif kind == "payments":
            merchant = row["merchant_id"]
            order = row["order_id"]
            details = (merchant, Decimal(row["order_amount"]), row["currency"], row["order_status"])
            if merchant_data.setdefault(merchant, row["merchant_name"]) != row["merchant_name"]:
                issue = "Merchant details conflict with another row or an existing merchant."
            elif order_data.setdefault(order, details) != details:
                issue = "Order details conflict with another row or an existing order."
        else:
            payment = payments.get(row["payment_id"])
            if payment is None:
                issue = "The referenced payment is missing from this workspace."
            elif kind == "settlements" and row["merchant_id"] != payment.merchant_id:
                issue = "Settlement merchant differs from the payment merchant."
            elif kind == "refunds" and row["order_id"] != payment.order_id:
                issue = "Refund order differs from the payment order."
            elif kind == "taxes" and payment.tax_amount != 0:
                issue = "The payment already has an inline tax amount."
            elif kind in {"refunds", "fees", "adjustments", "taxes"} and payment.currency == "JPY" and Decimal(row["amount"]) % 1:
                issue = "The payment currency requires whole amounts."
        if issue:
            errors.append({"row": record["row"], "message": issue})
    return errors, merchants, orders


def lock_workspace(db):
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:workspace, 0))"),
               {"workspace": "financial-import:" + str(db.info["organization_id"])})


BATCH_FIELDS = "id, kind, source, status, record_count, errors, created_at, actor_id, committed_at, committed_by"


def preview_batch(db, actor, kind, raw, *, commit=True, source="csv"):
    lock_workspace(db)
    digest = hashlib.sha256(source.encode() + b"\0")
    digest.update(raw)
    fingerprint = digest.hexdigest()
    match = db.execute(text(f"SELECT {BATCH_FIELDS}, staged FROM financial_imports WHERE kind=:kind AND fingerprint=:digest"),
                       {"kind": kind, "digest": fingerprint}).mappings().first()
    if match and match["status"] == "committed":
        return batch_view(match)
    if not match and source == "csv":
        recent = db.execute(text("""
            SELECT count(*) FROM financial_imports
            WHERE source='csv' AND created_at > now() - interval '1 hour'
        """)).scalar_one()
        if recent >= MAX_PREVIEWS_PER_HOUR:
            raise PreviewLimitReached
    records, errors = parse_csv(kind, raw)
    if not errors:
        errors, _, _ = validate(db, kind, records)
    args = {"org": db.info["organization_id"], "id": match["id"] if match else uuid4(), "actor": actor, "kind": kind,
            "digest": fingerprint, "source": source, "status": "invalid" if errors else "ready", "count": len(records),
            "errors": json.dumps(errors), "staged": json.dumps(records)}
    result = db.execute(text(f"""
        INSERT INTO financial_imports (organization_id,id,actor_id,kind,fingerprint,source,status,record_count,errors,staged)
        VALUES (:org,:id,:actor,:kind,:digest,:source,:status,:count,CAST(:errors AS jsonb),CAST(:staged AS jsonb))
        ON CONFLICT (organization_id,kind,fingerprint) DO UPDATE SET
            status=EXCLUDED.status, errors=EXCLUDED.errors, staged=EXCLUDED.staged
        RETURNING {BATCH_FIELDS}, staged
    """), args).mappings().one()
    if commit:
        db.commit()
    return batch_view(result)


def batch_view(batch):
    result = dict(batch)
    result["preview"] = result.pop("staged", [])[:20]
    return result


def get_batch(db, batch_id):
    return db.execute(text(f"SELECT {BATCH_FIELDS}, staged FROM financial_imports WHERE id=:id"), {"id": batch_id}).mappings().first()


def confirm_batch(db, actor, batch_id, *, commit=True):
    lock_workspace(db)
    batch = get_batch(db, batch_id)
    if batch is None or batch["status"] != "ready":
        return batch_view(batch) if batch else None
    kind, records = batch["kind"], batch["staged"]
    errors, merchants, orders = validate(db, kind, records)
    if errors:
        result = db.execute(text(f"""
            UPDATE financial_imports SET status='invalid',errors=CAST(:errors AS jsonb)
            WHERE id=:id RETURNING {BATCH_FIELDS}, staged
        """), {"errors": json.dumps(errors), "id": batch_id}).mappings().one()
    else:
        organization = db.info["organization_id"]
        financial_rows = []
        for record in records:
            row = record["data"].copy()
            for field in TIMESTAMPS.intersection(row):
                row[field] = datetime.fromisoformat(row[field])
            if kind == "payments":
                merchant, order = row["merchant_id"], row["order_id"]
                name, order_amount, order_status = (row.pop(field) for field in ("merchant_name", "order_amount", "order_status"))
                when = row["payment_timestamp"]
                if merchant not in merchants:
                    merchants[merchant] = Merchant(organization_id=organization, merchant_id=merchant, name=name, created_at=when)
                    db.add(merchants[merchant])
                if order not in orders:
                    orders[order] = Order(organization_id=organization, order_id=order, merchant_id=merchant,
                                          amount=Decimal(order_amount), currency=row["currency"], status=order_status, created_at=when)
                    db.add(orders[order])
            financial_rows.append({**row, "amount": Decimal(row["amount"]), "organization_id": organization})
        db.flush()
        if kind == "taxes":
            db.execute(text("INSERT INTO payment_taxes (organization_id,payment_id,amount) VALUES (:organization_id,:payment_id,:amount)"), financial_rows)
        else:
            db.execute(insert(MODELS[kind]), financial_rows)
        db.execute(text("""
            INSERT INTO financial_import_records (organization_id,import_id,kind,business_id)
            VALUES (:org,:id,:kind,:key)
        """), [{"org": organization, "id": batch_id, "kind": kind, "key": record["data"][KEYS[kind]]} for record in records])
        db.execute(text("""
            INSERT INTO audit_logs (organization_id,transaction_id,verified_actor_id,actor,action,new_state,reason,created_at)
            VALUES (:org,:payment,:actor,:display,'FINANCIAL_IMPORT','COMMITTED',:reason,now())
        """), [{"org": organization, "payment": payment, "actor": actor, "display": str(actor), "reason": str(batch_id)}
                 for payment in sorted({record["data"]["payment_id"] for record in records})])
        result = db.execute(text(f"""
            UPDATE financial_imports SET status='committed',staged='[]',committed_at=now(),committed_by=:actor
            WHERE id=:id RETURNING {BATCH_FIELDS}, staged
        """), {"actor": actor, "id": batch_id}).mappings().one()
    if commit:
        db.commit()
    return batch_view(result)
