from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.reconciliation import (
    ReconciliationResult,
    ReconciliationRun,
)
from app.services.reconciliation.currency_totals import comparable_difference, currency_totals


def create_reconciliation_run(
    db: Session,
    total_records: int = 0,
    *,
    run_id: str | None = None,
) -> ReconciliationRun:
    """
    Create a new reconciliation run.

    The caller owns the database transaction.
    No commit is performed here.
    """

    run = ReconciliationRun(
        run_id=run_id or f"RUN_{uuid4().hex[:12].upper()}",
        status="CREATED",
        total_records=total_records,
        matched_records=0,
        exception_count=0,
        started_at=datetime.now(UTC),
        completed_at=None,
    )

    db.add(run)
    db.flush()

    return run


def mark_run_running(
    db: Session,
    run: ReconciliationRun,
) -> ReconciliationRun:
    """
    Mark a reconciliation run as actively processing.

    The caller owns the database transaction.
    """

    run.status = "RUNNING"
    run.started_at = datetime.now(UTC)

    db.flush()

    return run


def complete_reconciliation_run(
    db: Session,
    run: ReconciliationRun,
    total_records: int,
    matched_records: int,
    exception_count: int,
) -> ReconciliationRun:
    """
    Mark a reconciliation run as successfully completed.

    The caller owns the database transaction.
    """

    run.status = "COMPLETED"
    run.total_records = total_records
    run.matched_records = matched_records
    run.exception_count = exception_count
    run.completed_at = datetime.now(UTC)

    db.flush()

    return run


def fail_reconciliation_run(
    db: Session,
    run: ReconciliationRun,
) -> ReconciliationRun:
    """
    Mark a reconciliation run as failed.

    The caller owns the database transaction.
    """

    run.status = "FAILED"
    run.completed_at = datetime.now(UTC)

    db.flush()

    return run


def get_reconciliation_run(
    db: Session,
    run_id: str,
) -> ReconciliationRun | None:
    """
    Retrieve a reconciliation run by its public run ID.
    """

    return (
        db.query(ReconciliationRun)
        .filter(
            ReconciliationRun.run_id == run_id
        )
        .first()
    )


def list_reconciliation_runs(
    db: Session,
) -> list[ReconciliationRun]:
    """
    Return reconciliation runs ordered by newest first.
    """

    return (
        db.query(ReconciliationRun)
        .order_by(ReconciliationRun.id.desc())
        .all()
    )


def get_reconciliation_run_details(
    db: Session,
    run_id: str,
) -> dict | None:
    """
    Return detailed information for a reconciliation run.

    Includes:

    - Run metadata
    - All reconciliation results
    - Status distribution
    - Financial difference summary
    """

    run = get_reconciliation_run(
        db=db,
        run_id=run_id,
    )

    if run is None:
        return None

    results = (
        db.query(ReconciliationResult)
        .filter(
            ReconciliationResult.run_id == run_id
        )
        .order_by(ReconciliationResult.id)
        .all()
    )

    # ---------------------------------------------------------
    # Status distribution
    # ---------------------------------------------------------

    status_distribution = {
        "MATCHED": 0,
        "AMOUNT_MISMATCH": 0,
        "MISSING_SETTLEMENT": 0,
        "CURRENCY_MISMATCH": 0,
    }

    totals = currency_totals(results)

    serialized_results = []

    # ---------------------------------------------------------
    # Serialize results
    # ---------------------------------------------------------

    for result in results:
        status = result.status

        if status not in status_distribution:
            status_distribution[status] = 0

        status_distribution[status] += 1

        difference = comparable_difference(result)

        serialized_results.append(
            {
                "transaction_id": result.transaction_id,
                "status": result.status,
                "expected_currency": result.expected_currency,
                "actual_currency": result.actual_currency,
                "expected_amount": (
                    str(result.expected_amount)
                    if result.expected_amount is not None
                    else None
                ),
                "actual_amount": (
                    str(result.actual_amount)
                    if result.actual_amount is not None
                    else None
                ),
                "difference": (
                    str(difference) if difference is not None else None
                ),
                "match_method": result.match_method,
                "match_confidence": (
                    float(result.match_confidence)
                    if result.match_confidence is not None
                    else None
                ),
                "created_at": result.created_at,
            }
        )

    # ---------------------------------------------------------
    # Return structured run details
    # ---------------------------------------------------------

    return {
        "run": {
            "run_id": run.run_id,
            "status": run.status,
            "total_records": run.total_records,
            "matched_records": run.matched_records,
            "exception_count": run.exception_count,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
        },
        "summary": {
            "total_results": len(results),
            "matched": status_distribution.get(
                "MATCHED",
                0,
            ),
            "amount_mismatch": status_distribution.get(
                "AMOUNT_MISMATCH",
                0,
            ),
            "missing_settlement": status_distribution.get(
                "MISSING_SETTLEMENT",
                0,
            ),
            "currency_mismatch": status_distribution.get(
                "CURRENCY_MISMATCH",
                0,
            ),
            "total_financial_difference": totals["total_difference"],
            "financials_by_currency": totals["by_currency"],
            "unclassified_amounts": totals["unclassified_amounts"],
        },
        "status_distribution": status_distribution,
        "results": serialized_results,
    }
