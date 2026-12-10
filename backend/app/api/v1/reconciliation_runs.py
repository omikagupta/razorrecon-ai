
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.workspace_access import operate_workspace, read_workspace
from app.services.reconciliation.execution import run_once
from app.services.reconciliation.run_manager import (
    get_reconciliation_run_details,
    list_reconciliation_runs,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/reconciliation-runs",
    tags=["Reconciliation Runs"],
)


# =========================================================
# DATABASE DEPENDENCY
# =========================================================

# =========================================================
# RUN RECONCILIATION
# =========================================================

@router.post("")
def run_reconciliation(
    db: Session = Depends(operate_workspace),
    idempotency_key: Annotated[str | None, Header(
        max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$"
    )] = None,
):
    """
    Execute payment-settlement reconciliation.

    The reconciliation engine compares all payments
    against their settlements and persists:

    - Reconciliation results
    - Exceptions
    - Evidence
    - Audit logs
    - Reconciliation run metadata
    """

    try:
        run = run_once(db, idempotency_key)

        return {
            "message": "Reconciliation completed successfully.",
            "run": {
                "run_id": run.run_id,
                "status": run.status,
                "total_records": run.total_records,
                "matched_records": run.matched_records,
                "exception_count": run.exception_count,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
            },
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "RECONCILIATION_VALIDATION_ERROR",
                "message": str(exc),
            },
        )

    except Exception as exc:
        logger.error("reconciliation_failed error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "RECONCILIATION_FAILED",
                "message": "Reconciliation could not be completed.",
            },
        ) from exc


# =========================================================
# LIST RECONCILIATION RUNS
# =========================================================

@router.get("")
def get_reconciliation_runs(
    db: Session = Depends(read_workspace),
):
    """
    Return reconciliation run history.
    """

    runs = list_reconciliation_runs(db)

    return {
        "total": len(runs),
        "runs": [
            {
                "run_id": run.run_id,
                "status": run.status,
                "total_records": run.total_records,
                "matched_records": run.matched_records,
                "exception_count": run.exception_count,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
            }
            for run in runs
        ],
    }


# =========================================================
# GET DETAILED RECONCILIATION RUN
# =========================================================

@router.get("/{run_id}")
def get_reconciliation_run_details_endpoint(
    run_id: str,
    db: Session = Depends(read_workspace),
):
    """
    Return detailed information for a reconciliation run.

    Includes:
    - Run metadata
    - Reconciliation results
    - Status distribution
    - Financial difference summary
    """

    details = get_reconciliation_run_details(
        db=db,
        run_id=run_id,
    )

    if details is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "RECONCILIATION_RUN_NOT_FOUND",
                "message": (
                    f"Reconciliation run {run_id} was not found."
                ),
                "run_id": run_id,
            },
        )

    return details
