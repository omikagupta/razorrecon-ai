"""Verified financial imports and payment explorer."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.api.v1.accounts import require_account, require_account_origin, session_token
from app.api.v1.workspace_access import OPERATIONS_ROLES
from app.db.workspace import workspace_session
from app.services.ingestion.workspace_csv import (
    BATCH_FIELDS, MAX_BYTES, SCHEMAS, PreviewLimitReached, batch_view, confirm_batch, get_batch,
    lock_workspace, preview_batch, template,
)

router = APIRouter(prefix="/api/v1", tags=["Financial workspace"])


def financial_reader(request: Request, account=Depends(require_account)):
    with workspace_session(account["organization_id"], session_token(request)) as db:
        db.info["actor_id"] = account["id"]
        db.info["workspace_role"] = account["role"]
        yield db


def financial_writer(request: Request, account=Depends(require_account)):
    require_account_origin(request)
    if account["role"] not in OPERATIONS_ROLES:
        raise HTTPException(403, "Import operations permission is required.")
    with workspace_session(account["organization_id"], session_token(request)) as db:
        db.info["actor_id"] = account["id"]
        yield db


Reader = Annotated[object, Depends(financial_reader)]
Writer = Annotated[object, Depends(financial_writer)]
Page = Annotated[int, Query(ge=1, le=10000)]


def require_kind(kind):
    if kind not in SCHEMAS:
        raise HTTPException(404, "Unknown financial record type.")


def rows(db, query, args=None):
    return [
        {key: format(value, ".2f") if isinstance(value, Decimal) else value for key, value in row.items()}
        for row in db.execute(text(query), args or {}).mappings()
    ]


@router.get("/imports/templates/{kind}")
def download_template(kind: str, db: Reader):
    require_kind(kind)
    return PlainTextResponse(template(kind), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'})


@router.post("/imports/preview/{kind}")
async def upload_preview(kind: str, request: Request, db: Writer):
    require_kind(kind)
    if request.headers.get("content-type", "").split(";")[0].lower() != "text/csv":
        raise HTTPException(415, "Upload a UTF-8 CSV file.")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "CSV files are limited to 128 KiB.")
        raw.extend(chunk)
    try:
        return await run_in_threadpool(preview_batch, db, db.info["actor_id"], kind, raw)
    except PreviewLimitReached:
        raise HTTPException(429, "This workspace has reached its hourly CSV preview limit.") from None


@router.get("/imports")
def import_history(db: Reader, page: Page = 1):
    items = rows(db, f"""SELECT {BATCH_FIELDS} FROM financial_imports
        ORDER BY created_at DESC,id DESC LIMIT 21 OFFSET :offset""", {"offset": (page - 1) * 20})
    for item in items:
        item["error_count"] = len(item.pop("errors"))
    return {"items": items[:20], "has_next": len(items) > 20}


@router.get("/imports/{batch_id}")
def import_detail(batch_id: UUID, db: Reader):
    batch = get_batch(db, batch_id)
    if batch is None:
        raise HTTPException(404, "Import batch was not found.")
    return batch_view(batch)


@router.post("/imports/{batch_id}/confirm")
def commit_import(batch_id: UUID, db: Writer):
    try:
        result = confirm_batch(db, db.info["actor_id"], batch_id)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A conflicting record prevented this import. No records were committed.") from None
    if result is None:
        raise HTTPException(404, "Import batch was not found.")
    return result


class SyntheticConfirmation(BaseModel):
    confirmed: bool


@router.post("/imports/synthetic/load")
def load_synthetic(data: SyntheticConfirmation, db: Writer):
    if not data.confirmed:
        raise HTTPException(422, "Confirm that you want synthetic evaluation records in this workspace.")
    actor = db.info["actor_id"]
    lock_workspace(db)
    try:
        for kind in SCHEMAS:
            raw = template(kind).replace("sample-", "ml-evaluation-v1-").encode()
            batch = preview_batch(db, actor, kind, raw, commit=False, source="synthetic")
            result = confirm_batch(db, actor, batch["id"], commit=False)
            if result["status"] != "committed":
                raise HTTPException(409, "The evaluation dataset conflicts with workspace records. No records were added.")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The evaluation dataset conflicts with workspace records. No records were added.") from None
    return {"status": "committed", "payment_id": "ml-evaluation-v1-pay"}


PAYMENT_COLUMNS = """p.payment_id, p.order_id, p.merchant_id, p.amount, p.currency, p.status,
    p.payment_timestamp, COALESCE(t.amount, p.tax_amount) AS tax_amount, records.import_id, batch.source,
    outcome.status AS outcome, outcome.run_id"""
PAYMENT_JOINS = """
    LEFT JOIN financial_import_records records ON (records.organization_id,records.kind,records.business_id)
        = (p.organization_id,'payments',p.payment_id)
    LEFT JOIN financial_imports batch ON (batch.organization_id,batch.id) = (records.organization_id,records.import_id)
    LEFT JOIN payment_taxes t ON (t.organization_id,t.payment_id) = (p.organization_id,p.payment_id)
    LEFT JOIN LATERAL (
        SELECT status, run_id, expected_currency FROM reconciliation_results r
        WHERE (r.organization_id,r.transaction_id) = (p.organization_id,p.payment_id)
            AND (CAST(:selected_run AS text) IS NULL OR r.run_id=:selected_run)
        ORDER BY r.id DESC LIMIT 1
    ) outcome ON true
"""


@router.get("/transactions")
def transactions(
    db: Reader, page: Page = 1, q: Annotated[str, Query(max_length=50)] = "",
    currency: Annotated[str, Query(pattern="^[A-Z]{3}$")] = "",
    status: Annotated[str, Query(max_length=30)] = "",
    outcome: Annotated[str, Query(max_length=50)] = "",
    start: date | None = None, end: date | None = None, import_id: UUID | None = None,
    run_id: Annotated[str | None, Query(max_length=100)] = None,
    report_scope: bool = False,
):
    if start and end and start > end or end == date.max:
        raise HTTPException(422, "Use a valid date range.")
    filters = ["p.organization_id = :org"]
    args = {"org": db.info["organization_id"], "offset": (page - 1) * 20, "selected_run": run_id}
    if run_id:
        filters.append("outcome.run_id IS NOT NULL")
    for value, expression, name in (
        (currency, "(CASE WHEN outcome.run_id IS NULL THEN p.currency ELSE outcome.expected_currency END)=:currency"
         if report_scope else "p.currency=:currency", "currency"), (status, "p.status=:status", "status"),
        (outcome, "outcome.status=:outcome", "outcome"), (start, "p.payment_timestamp>=:start", "start"),
        (end + timedelta(days=1) if end else None, "p.payment_timestamp<:end", "end"),
        (import_id, """EXISTS (SELECT 1 FROM financial_import_records f WHERE f.organization_id=p.organization_id
                    AND f.import_id=:batch AND (
                      (f.kind IN ('payments','taxes') AND f.business_id=p.payment_id)
                      OR (f.kind='settlements' AND EXISTS (SELECT 1 FROM settlements s WHERE s.organization_id=p.organization_id AND s.payment_id=p.payment_id AND s.settlement_id=f.business_id))
                      OR (f.kind='refunds' AND EXISTS (SELECT 1 FROM refunds s WHERE s.organization_id=p.organization_id AND s.payment_id=p.payment_id AND s.refund_id=f.business_id))
                      OR (f.kind='fees' AND EXISTS (SELECT 1 FROM fees s WHERE s.organization_id=p.organization_id AND s.payment_id=p.payment_id AND s.fee_id=f.business_id))
                      OR (f.kind='adjustments' AND EXISTS (SELECT 1 FROM adjustments s WHERE s.organization_id=p.organization_id AND s.payment_id=p.payment_id AND s.adjustment_id=f.business_id))
                    ))""", "batch"),
        (q, "(starts_with(lower(p.payment_id),lower(:q)) OR starts_with(lower(p.order_id),lower(:q)) OR starts_with(lower(p.merchant_id),lower(:q)))", "q"),
    ):
        if value:
            filters.append(expression)
            args[name] = value
    items = rows(db, f"""SELECT {PAYMENT_COLUMNS} FROM payments p {PAYMENT_JOINS}
        WHERE {' AND '.join(filters)} ORDER BY p.payment_timestamp DESC,p.id DESC LIMIT 21 OFFSET :offset""", args)
    return {"items": items[:20], "has_next": len(items) > 20}


@router.get("/transactions/{payment_id}")
def transaction_detail(payment_id: Annotated[str, Path(max_length=50)], db: Reader):
    args = {"id": payment_id, "selected_run": None}
    payment = rows(db, f"SELECT {PAYMENT_COLUMNS} FROM payments p {PAYMENT_JOINS} WHERE p.payment_id=:id", args)
    if not payment:
        raise HTTPException(404, "Payment was not found.")
    related = {}
    for table, columns in {
        "settlements": "settlement_id, amount, currency, settlement_timestamp",
        "refunds": "refund_id, amount, status, refund_timestamp",
        "fees": "fee_id, amount, fee_type, created_at",
        "adjustments": "adjustment_id, amount, adjustment_type, created_at",
    }.items():
        related[table] = rows(db, f"SELECT {columns} FROM {table} WHERE payment_id=:id ORDER BY id DESC LIMIT 20", args)
    return {
        "payment": payment[0], **related,
        "exceptions": rows(db, "SELECT exception_id, exception_type, status FROM exceptions WHERE transaction_id=:id ORDER BY id DESC LIMIT 20", args),
        "runs": rows(db, "SELECT run_id, status FROM reconciliation_results WHERE transaction_id=:id ORDER BY id DESC LIMIT 20", args),
    }
