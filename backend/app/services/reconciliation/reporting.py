"""Read persisted reconciliation results and live financial components."""

import csv
import io
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import text

EXPORT_ROWS = 1000
EXPORT_BYTES = 256 * 1024
EXPORT_TRANSACTION_FIELDS = (
    "payment_id", "payment_timestamp_utc", "outcome", "run_id", "expected_currency",
    "expected_amount", "actual_currency", "actual_amount", "comparable_difference",
)


def date_args(start, end):
    if (start and end and start > end) or end == date.max:
        raise HTTPException(422, "Use a valid inclusive UTC date range.")
    return {"start": start, "end": end + timedelta(days=1) if end else None}


def sql_scope(db, start, end, currency, run_id, *, materialized=True):
    args = {"org": db.info["organization_id"], **date_args(start, end), "currency": currency, "run": run_id}
    if run_id:
        run = db.execute(text("""
            SELECT run_id, status, started_at, completed_at FROM reconciliation_runs
            WHERE organization_id=:org AND run_id=:run
        """), args).mappings().first()
        if run is None:
            raise HTTPException(404, "Reconciliation run was not found.")
        join = """JOIN reconciliation_results r ON r.organization_id=p.organization_id
                  AND r.transaction_id=p.payment_id AND r.run_id=:run"""
        expected_currency, expected_amount = "r.expected_currency", "r.expected_amount"
    else:
        run = None
        join = """LEFT JOIN LATERAL (
            SELECT rr.* FROM reconciliation_results rr WHERE rr.organization_id=p.organization_id
              AND rr.transaction_id=p.payment_id ORDER BY rr.id DESC LIMIT 1
        ) r ON true"""
        expected_currency = "CASE WHEN r.id IS NULL THEN p.currency ELSE r.expected_currency END"
        expected_amount = "CASE WHEN r.id IS NULL THEN p.amount ELSE r.expected_amount END"
    scope = f"""
        WITH scope AS {"MATERIALIZED" if materialized else "NOT MATERIALIZED"} (
            SELECT p.payment_id, p.payment_timestamp AS payment_timestamp_utc, p.currency AS payment_currency,
                p.tax_amount, COALESCE(r.status,'NOT_RECONCILED') AS outcome, r.run_id,
                {expected_currency} AS expected_currency, {expected_amount} AS expected_amount,
                CASE WHEN r.status NOT IN ('DUPLICATE_SETTLEMENT','MISSING_SETTLEMENT') THEN r.actual_currency END AS actual_currency,
                CASE WHEN r.status NOT IN ('DUPLICATE_SETTLEMENT','MISSING_SETTLEMENT') THEN r.actual_amount END AS actual_amount,
                CASE WHEN r.status IN ('MATCHED','AMOUNT_MISMATCH') AND r.actual_currency=r.expected_currency
                    THEN r.difference END AS comparable_difference
            FROM payments p {join}
            WHERE p.organization_id=:org
                AND (CAST(:start AS date) IS NULL OR p.payment_timestamp>=:start)
                AND (CAST(:end AS date) IS NULL OR p.payment_timestamp<:end)
                AND (CAST(:currency AS text) IS NULL OR {expected_currency}=:currency)
        )
    """
    return scope, args, dict(run) if run else None


def overview(db, start, end, currency, run_id):
    scope, args, run = sql_scope(db, start, end, currency, run_id)
    components = "" if run_id else """
        UNION ALL SELECT 'refunds', s.payment_currency, count(*), sum(c.amount)
            FROM scope s JOIN refunds c ON c.organization_id=:org AND c.payment_id=s.payment_id GROUP BY s.payment_currency
        UNION ALL SELECT 'fees', s.payment_currency, count(*), sum(c.amount)
            FROM scope s JOIN fees c ON c.organization_id=:org AND c.payment_id=s.payment_id GROUP BY s.payment_currency
        UNION ALL SELECT 'adjustments', s.payment_currency, count(*), sum(c.amount)
            FROM scope s JOIN adjustments c ON c.organization_id=:org AND c.payment_id=s.payment_id GROUP BY s.payment_currency
        UNION ALL SELECT 'taxes', s.payment_currency, count(*), sum(COALESCE(t.amount,s.tax_amount))
            FROM scope s LEFT JOIN payment_taxes t ON t.organization_id=:org AND t.payment_id=s.payment_id
            WHERE t.payment_id IS NOT NULL OR s.tax_amount<>0 GROUP BY s.payment_currency
    """
    data = db.execute(text(scope + """
        SELECT 'outcome' AS metric, outcome AS denomination, count(*) AS records, NULL::numeric AS amount
            FROM scope GROUP BY outcome
        UNION ALL SELECT 'expected', expected_currency, count(*), sum(expected_amount)
            FROM scope WHERE expected_amount IS NOT NULL GROUP BY expected_currency
        UNION ALL SELECT 'settlement', actual_currency, count(*), sum(actual_amount)
            FROM scope WHERE actual_amount IS NOT NULL GROUP BY actual_currency
        UNION ALL SELECT 'absolute_difference', expected_currency, count(*), sum(abs(comparable_difference))
            FROM scope WHERE comparable_difference IS NOT NULL GROUP BY expected_currency
    """ + components + " ORDER BY metric, denomination"), args).mappings()
    outcomes, money, unknown = {}, [], {}
    for row in data:
        metric, denomination, count, amount = row.values()
        if metric == "outcome":
            outcomes[denomination] = count
        elif denomination is None:
            unknown[metric] = count
        else:
            money.append({"metric": metric, "currency": denomination, "records": count, "amount": format(amount, ".2f")})
    return {
        "scope": "persisted_run" if run_id else "live_payments_latest_persisted_outcome",
        "generated_at": datetime.now(UTC),
        "run": run, "payment_count": sum(outcomes.values()), "outcomes": outcomes,
        "categories": {
            "matched": outcomes.get("MATCHED", 0),
            "ambiguous": outcomes.get("DUPLICATE_SETTLEMENT", 0),
            "unmatched": sum(outcomes.get(key, 0) for key in ("MISSING_SETTLEMENT", "AMOUNT_MISMATCH", "CURRENCY_MISMATCH")),
            "unreconciled": outcomes.get("NOT_RECONCILED", 0),
        },
        "money": money, "unknown_currency_records": unknown,
        "financial_components_available": not bool(run_id),
    }


def transaction_export(db, start, end, currency, run_id):
    scope, args, _ = sql_scope(db, start, end, currency, run_id, materialized=False)
    return db.execute(text(scope + f"""
        SELECT {', '.join(EXPORT_TRANSACTION_FIELDS)} FROM scope
        ORDER BY payment_timestamp_utc DESC,payment_id LIMIT {EXPORT_ROWS + 1}
    """), args).all()


def csv_cell(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        return value
    leading = value.lstrip()
    if value.startswith(("\t", "\r", "\n")) or leading.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
        return "'" + value
    return value


def encode_export(headings, data):
    if len(data) > EXPORT_ROWS:
        return None
    file = io.StringIO(newline="")
    writer = csv.writer(file, dialect="excel")
    writer.writerow(headings)
    for row in data:
        writer.writerow(csv_cell(value) for value in row)
        if file.tell() > EXPORT_BYTES:
            return None
    encoded = file.getvalue().encode("utf-8")
    return encoded if len(encoded) <= EXPORT_BYTES else None
