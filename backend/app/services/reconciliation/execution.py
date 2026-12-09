import json
from hashlib import sha256

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.reconciliation.engine import run_payment_settlement_reconciliation
from app.services.reconciliation.persistence import persist_reconciliation_results
from app.services.reconciliation.run_manager import get_reconciliation_run


def run_once(db: Session, idempotency_key: str | None = None):
    organization_id = db.info["organization_id"]
    results = None
    if idempotency_key is None:
        results = run_payment_settlement_reconciliation(db)
        identity = "snapshot:" + json.dumps(results, sort_keys=True, default=str)
    else:
        identity = "key:" + idempotency_key

    run_id = f"RUN_{sha256(identity.encode()).hexdigest()}"
    lock_id = int.from_bytes(
        sha256(f"{organization_id}:{run_id}".encode()).digest()[:8], "big", signed=True,
    )
    db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id})
    existing = get_reconciliation_run(db, run_id)
    if existing is not None:
        return existing
    if results is None:
        results = run_payment_settlement_reconciliation(db)
    return persist_reconciliation_results(db=db, results=results, run_id=run_id)
