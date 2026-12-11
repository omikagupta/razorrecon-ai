"""Verified reports, bounded exports and redacted audit activity."""

import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.v1.accounts import require_account_origin
from app.api.v1.financial_workspace import Page, Reader
from app.api.v1.workspace_access import OPERATIONS_ROLES
from app.services.reconciliation.reporting import (
    EXPORT_TRANSACTION_FIELDS, date_args, encode_export, overview, transaction_export,
)

router = APIRouter(prefix="/api/v1", tags=["Reports and audit"])
AUDIT_ROLES = frozenset({"owner", "admin", "auditor"})
EXPORT_ROLES = OPERATIONS_ROLES | {"auditor"}


def bounded_reader(db: Reader):
    db.execute(text("SET LOCAL statement_timeout = '8s'"))
    try:
        yield db
    except OperationalError as error:
        if getattr(error.orig, "pgcode", None) != "57014":
            raise
        db.rollback()
        raise HTTPException(503, "The query timed out. Narrow the date or run filters and retry.") from None


ReportReader = Annotated[object, Depends(bounded_reader)]


def report_filters(
    start: date | None = None, end: date | None = None,
    currency: Annotated[str | None, Query(pattern="^[A-Z]{3}$")] = None,
    run_id: Annotated[str | None, Query(max_length=100)] = None,
):
    return {"start": start, "end": end, "currency": currency, "run_id": run_id}


Filters = Annotated[dict, Depends(report_filters)]


@router.get("/reports")
def report(db: ReportReader, filters: Filters, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return overview(db, **filters)


@router.get("/reports/runs")
def report_runs(db: ReportReader, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"runs": [dict(row) for row in db.execute(text("""
        SELECT run_id,status,started_at FROM reconciliation_runs
        WHERE organization_id=:org ORDER BY started_at DESC,id DESC LIMIT 50
    """), {"org": db.info["organization_id"]}).mappings()]}


@router.post("/reports/export/{kind}")
def export(kind: Literal["overview", "transactions"], request: Request, db: ReportReader, filters: Filters):
    require_account_origin(request)
    if db.info["workspace_role"] not in EXPORT_ROLES:
        raise HTTPException(403, "Export permission is required.")
    if kind == "transactions":
        headings = EXPORT_TRANSACTION_FIELDS
        data = transaction_export(db, **filters)
    else:
        headings = ("section", "metric", "currency", "record_count", "amount")
        report_data = overview(db, **filters)
        data = [("outcomes", key, None, count, None) for key, count in report_data["outcomes"].items()]
        data.extend(("money", entry["metric"], entry["currency"], entry["records"], Decimal(entry["amount"]))
                    for entry in report_data["money"])
        data.extend(("currency_unavailable", key, None, count, None)
                    for key, count in report_data["unknown_currency_records"].items())
    csv = encode_export(headings, data)
    db.execute(text("""
        INSERT INTO report_export_events (organization_id,id,actor_id,report_type,filters,outcome,row_count)
        VALUES (:org,:id,:actor,:kind,CAST(:filters AS jsonb),:outcome,:count)
    """), {
        "org": db.info["organization_id"], "id": uuid4(), "actor": db.info["actor_id"], "kind": kind,
        "filters": json.dumps(filters, default=str), "outcome": "limit" if csv is None else "generated",
        "count": len(data),
    })
    db.commit()
    if csv is None:
        raise HTTPException(413, "The export exceeds its size or row budget. Narrow the date, currency or run filters.")
    return Response(csv, media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="maritime-{kind}.csv"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })


AUDIT_QUERY = """
    WITH activity AS (
        SELECT 'import:' || id AS event_id, 'IMPORT_COMMITTED' AS action, 'import' AS entity,
               id::text AS entity_id, committed_at AS occurred_at, committed_by AS actor_id,
               record_count, status AS outcome, NULL::jsonb AS filters
          FROM financial_imports WHERE organization_id=:org AND status='committed'
        UNION ALL
        SELECT 'run:' || id, 'RECONCILIATION_RUN', 'run', run_id,
               COALESCE(completed_at,started_at) AT TIME ZONE 'UTC', NULL::uuid,
               total_records, status, NULL::jsonb
          FROM reconciliation_runs WHERE organization_id=:org
        UNION ALL
        SELECT 'review:' || id, 'EXCEPTION_REVIEW', 'exception', exception_id,
               created_at AT TIME ZONE 'UTC', verified_actor_id, NULL::integer, action, NULL::jsonb
          FROM human_reviews WHERE organization_id=:org
        UNION ALL
        SELECT 'export:' || id, 'REPORT_EXPORT', 'report', report_type,
               created_at, actor_id, row_count, outcome, filters
          FROM report_export_events WHERE organization_id=:org
        UNION ALL
        SELECT 'ledger:' || id, action, 'transaction', transaction_id,
               created_at AT TIME ZONE 'UTC', verified_actor_id, NULL::integer, new_state, NULL::jsonb
          FROM audit_logs WHERE organization_id=:org AND action IN ('RECONCILIATION_MATCHED','EXCEPTION_CREATED')
    )
    SELECT * FROM activity
    WHERE (CAST(:start AS date) IS NULL OR occurred_at>=CAST(:start AS date)::timestamp AT TIME ZONE 'UTC')
      AND (CAST(:end AS date) IS NULL OR occurred_at<CAST(:end AS date)::timestamp AT TIME ZONE 'UTC')
      AND (CAST(:action AS text) IS NULL OR action=:action)
      AND (CAST(:actor AS uuid) IS NULL OR actor_id=:actor)
      AND (CAST(:entity AS text) IS NULL OR entity=:entity)
    ORDER BY occurred_at DESC,event_id DESC
    LIMIT 21 OFFSET :offset
"""


@router.get("/audit")
def audit_activity(
    db: ReportReader, response: Response, page: Page = 1,
    start: date | None = None, end: date | None = None, actor: UUID | None = None,
    action: Annotated[str | None, Query(max_length=40)] = None,
    entity: Literal["import", "run", "exception", "report", "transaction"] | None = None,
):
    if db.info["workspace_role"] not in AUDIT_ROLES:
        raise HTTPException(403, "Audit metadata requires an owner, administrator or auditor.")
    response.headers["Cache-Control"] = "no-store"
    data = db.execute(text(AUDIT_QUERY), {
        "org": db.info["organization_id"], **date_args(start, end), "actor": actor,
        "action": action, "entity": entity, "offset": (page - 1) * 20,
    }).mappings().all()
    return {"items": [dict(row) for row in data[:20]], "has_next": len(data) > 20}
