"""Versioned evidence from the exact run and captured source records."""

import json
import re
from hashlib import sha256

from sqlalchemy import func, select

from app.models.ownership import assert_organization
from app.models.reconciliation import Evidence, ReconciliationResult

VERSION = "4A.1"
MAX_EVIDENCE = 60
MAX_PACKAGE_BYTES = 24_576
OUTCOMES = frozenset({"MATCHED", "AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "CURRENCY_MISMATCH", "DUPLICATE_SETTLEMENT"})
SOURCES = {
    "payments": "payment", "orders": "order", "settlements": "settlement",
    "refunds": "refund", "fees": "fee", "adjustments": "adjustment",
}


def exact(value):
    return str(value) if value is not None else None


def captured_fields(snapshot):
    fields = {}
    for key in ("amount", "tax_amount"):
        value = (snapshot or {}).get(key)
        if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,16}\.[0-9]{2}", value):
            fields[key] = value
    currency = (snapshot or {}).get("currency")
    if isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency):
        fields["currency"] = currency
    return fields


def encoded(package):
    return json.dumps(package, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def evidence_package(db, exception):
    assert_organization(db, exception)
    scope = Evidence.organization_id == exception.organization_id, Evidence.exception_id == exception.exception_id
    total = db.scalar(select(func.count()).select_from(Evidence).where(*scope))
    records = db.scalars(select(Evidence).where(*scope).order_by(Evidence.id).limit(MAX_EVIDENCE)).all()
    result = None
    if exception.source_run_id:
        result = db.scalar(select(ReconciliationResult).where(
            ReconciliationResult.organization_id == exception.organization_id,
            ReconciliationResult.run_id == exception.source_run_id,
            ReconciliationResult.transaction_id == exception.transaction_id,
        ))
    items = [{"ref": "CASE", "kind": "exception", "status": exception.status, "type": exception.exception_type}]
    if result is not None:
        items.append({
            "ref": "RUN", "kind": "result", "run_id": result.run_id, "status": result.status,
            "expected_amount": exact(result.expected_amount), "actual_amount": exact(result.actual_amount),
            "expected_currency": result.expected_currency, "actual_currency": result.actual_currency,
            "recorded_difference": exact(result.difference),
        })
    for record in records:
        kind = SOURCES.get(record.source_table)
        if kind:
            items.append({
                "ref": f"E{record.id}", "kind": kind, "source_table": record.source_table,
                "source_record_id": record.source_record_id, "created_at": record.created_at.isoformat(),
                "fields": captured_fields(record.snapshot),
            })
    package = {
        "version": VERSION,
        "organization_id": str(exception.organization_id), "exception_id": exception.exception_id,
        "run_id": exception.source_run_id, "source_count": total, "source_omitted": total - (len(items) - 1 - int(result is not None)),
        "items": items,
    }
    while len(encoded(package)) > MAX_PACKAGE_BYTES and package["items"][-1]["ref"].startswith("E"):
        package["items"].pop()
        package["source_omitted"] += 1
    package["fingerprint"] = sha256(encoded(package)).hexdigest()
    return package


def deterministic_facts(package):
    result = next((item for item in package["items"] if item["kind"] == "result"), None)
    payments = [item for item in package["items"] if item["kind"] == "payment"]
    candidates = [item for item in package["items"] if item["kind"] == "settlement"]
    gaps = []
    if result is None or result["status"] not in OUTCOMES:
        gaps.append("No authoritative source-run result is linked.")
    if package["source_omitted"]:
        gaps.append("The source package is incomplete because evidence exceeds its supported scope or size.")
    if len(payments) != 1 or not payments[0]["fields"]:
        gaps.append("A single typed payment snapshot is unavailable.")
    conflict = False
    if result and not package["source_omitted"]:
        expected_count = {"MISSING_SETTLEMENT": 0, "MATCHED": 1, "AMOUNT_MISMATCH": 1, "CURRENCY_MISMATCH": 1}
        status = result["status"]
        conflict = package["items"][0]["type"] != status or (status in expected_count and len(candidates) != expected_count[status]) or (
            status == "DUPLICATE_SETTLEMENT" and len(candidates) < 2
        )
        if len(payments) == 1 and payments[0]["fields"]:
            payment = payments[0]["fields"]
            conflict |= (payment.get("currency"), payment.get("amount")) != (result["expected_currency"], result["expected_amount"])
        if len(candidates) == 1 and candidates[0]["fields"] and status in {"MATCHED", "AMOUNT_MISMATCH", "CURRENCY_MISMATCH"}:
            settlement = candidates[0]["fields"]
            conflict |= (settlement.get("currency"), settlement.get("amount")) != (result["actual_currency"], result["actual_amount"])
        if conflict:
            gaps.append("The captured evidence conflicts with the saved run result.")
    if any(not item["fields"] for item in candidates):
        gaps.append("A settlement has no typed snapshot.")
    return {
        "classification": result["status"] if result and result["status"] in OUTCOMES else "UNVERIFIED_RESULT",
        "result_reference": "RUN" if result else None,
        "settlement_candidates_in_package": len(candidates),
        "missing_information": gaps,
        "recommended_action": "HUMAN_REVIEW",
        "comparison_note": "Recorded amounts are independent of any fee, tax, refund or adjustment policy. "
                           "Missing settlement amounts are unavailable, not zero-value settlements.",
        "confidence_note": "Deterministic outcome; no calibrated confidence score.",
    }
