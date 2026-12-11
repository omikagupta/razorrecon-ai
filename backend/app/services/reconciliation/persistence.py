
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.reconciliation import (
    AuditLog,
    ExceptionRecord,
    ReconciliationResult,
    ReconciliationRun,
)
from app.services.reconciliation.evidence import generate_evidence
from app.services.reconciliation.run_manager import (
    complete_reconciliation_run,
    create_reconciliation_run,
    fail_reconciliation_run,
    get_reconciliation_run,
    mark_run_running,
)


def persist_reconciliation_results(
    db: Session,
    results: list[dict],
    *,
    run_id: str | None = None,
) -> ReconciliationRun:
    """
    Persist reconciliation results within a managed
    reconciliation run lifecycle.

    Lifecycle:

        CREATED
           ↓
        RUNNING
           ↓
        COMPLETED

    If processing fails:

        CREATED/RUNNING
           ↓
        FAILED

    The reconciliation run itself is committed before
    financial processing begins so that a failed run
    remains permanently auditable.

    Financial result records are persisted atomically.
    """

    # ---------------------------------------------------------
    # 1. Validate input before creating a run
    # ---------------------------------------------------------

    if not results:
        raise ValueError(
            "Cannot persist an empty reconciliation result set."
        )

    organization_id = db.info.get("organization_id")
    if organization_id is not None and any(row.get("organization_id") != organization_id for row in results):
        raise ValueError("Reconciliation results must originate in the active organization.")

    transaction_ids = [
        result.get("payment_id")
        for result in results
    ]

    if any(
        transaction_id is None
        for transaction_id in transaction_ids
    ):
        raise ValueError(
            "Every reconciliation result must contain payment_id."
        )

    if len(transaction_ids) != len(set(transaction_ids)):
        raise ValueError(
            "Duplicate payment_id detected in reconciliation results."
        )

    # ---------------------------------------------------------
    # 2. Create reconciliation run
    # ---------------------------------------------------------

    run = create_reconciliation_run(
        db=db,
        total_records=len(results),
        run_id=run_id,
    )

    run = mark_run_running(
        db=db,
        run=run,
    )

    # Persist RUNNING state separately.
    #
    # This is intentional. If financial processing fails,
    # the run record survives and can be transitioned to FAILED.
    if run_id is None:
        db.commit()
        db.refresh(run)

    matched_count = 0
    exception_count = 0

    try:
        # -----------------------------------------------------
        # 3. Process reconciliation results
        # -----------------------------------------------------

        for result in results:
            result_status = result["status"]
            transaction_id = result["payment_id"]

            expected_amount = result["payment_amount"]
            actual_amount = result["settlement_amount"]

            # -------------------------------------------------
            # Calculate financial difference
            # -------------------------------------------------

            if result_status in {"CURRENCY_MISMATCH", "DUPLICATE_SETTLEMENT"}:
                difference = None
            elif actual_amount is None:
                # A missing settlement represents zero actual
                # settlement and therefore the full expected
                # amount is financial exposure.
                difference = Decimal(str(expected_amount))
            else:
                difference = (
                    Decimal(str(expected_amount))
                    - Decimal(str(actual_amount))
                )

            confidence = Decimal("1.0000")

            match_method = result.get(
                "match_method",
                "PAYMENT_ID",
            )

            # -------------------------------------------------
            # Persist reconciliation result
            # -------------------------------------------------

            reconciliation_result = ReconciliationResult(
                run_id=run.run_id,
                transaction_id=transaction_id,
                status=result_status,
                expected_amount=expected_amount,
                actual_amount=actual_amount,
                expected_currency=result.get("payment_currency"),
                actual_currency=result.get("settlement_currency"),
                difference=difference,
                match_method=match_method,
                match_confidence=confidence,
                created_at=datetime.now(UTC),
            )

            db.add(reconciliation_result)

            # -------------------------------------------------
            # MATCHED
            # -------------------------------------------------

            if result_status == "MATCHED":
                matched_count += 1

                db.add(
                    AuditLog(
                        transaction_id=transaction_id,
                        actor="SYSTEM",
                        action="RECONCILIATION_MATCHED",
                        previous_state=None,
                        new_state="MATCHED",
                        reason=(
                            "Payment amount matched "
                            "settlement amount."
                        ),
                        confidence=confidence,
                        created_at=datetime.now(UTC),
                    )
                )

            # -------------------------------------------------
            # AMOUNT MISMATCH
            # -------------------------------------------------

            elif result_status == "AMOUNT_MISMATCH":
                exception_count += 1

                exception = ExceptionRecord(
                    source_run_id=run.run_id,
                    exception_id=(
                        f"EXC_{uuid4().hex[:12].upper()}"
                    ),
                    transaction_id=transaction_id,
                    exception_type="AMOUNT_MISMATCH",
                    severity="HIGH",
                    status="OPEN",
                    confidence=confidence,
                    description=(
                        f"Payment amount {expected_amount} does not "
                        f"match settlement amount {actual_amount}. "
                        f"Difference: {difference}."
                    ),
                    created_at=datetime.now(UTC),
                )

                db.add(exception)
                db.flush()

                generate_evidence(
                    db=db,
                    exception=exception,
                )

                db.add(
                    AuditLog(
                        transaction_id=transaction_id,
                        actor="SYSTEM",
                        action="EXCEPTION_CREATED",
                        previous_state=None,
                        new_state="OPEN",
                        reason=(
                            "Settlement amount differs from "
                            "payment amount."
                        ),
                        confidence=confidence,
                        created_at=datetime.now(UTC),
                    )
                )

            # -------------------------------------------------
            # MISSING SETTLEMENT
            # -------------------------------------------------

            elif result_status == "MISSING_SETTLEMENT":
                exception_count += 1

                exception = ExceptionRecord(
                    source_run_id=run.run_id,
                    exception_id=(
                        f"EXC_{uuid4().hex[:12].upper()}"
                    ),
                    transaction_id=transaction_id,
                    exception_type="MISSING_SETTLEMENT",
                    severity="CRITICAL",
                    status="OPEN",
                    confidence=confidence,
                    description=(
                        f"No settlement found for payment "
                        f"{transaction_id}."
                    ),
                    created_at=datetime.now(UTC),
                )

                db.add(exception)
                db.flush()

                generate_evidence(
                    db=db,
                    exception=exception,
                )

                db.add(
                    AuditLog(
                        transaction_id=transaction_id,
                        actor="SYSTEM",
                        action="EXCEPTION_CREATED",
                        previous_state=None,
                        new_state="OPEN",
                        reason=(
                            "Payment has no corresponding "
                            "settlement."
                        ),
                        confidence=confidence,
                        created_at=datetime.now(UTC),
                    )
                )

            # -------------------------------------------------
            # CURRENCY MISMATCH OR AMBIGUOUS SETTLEMENT
            # -------------------------------------------------

            elif result_status in {"CURRENCY_MISMATCH", "DUPLICATE_SETTLEMENT"}:
                exception_count += 1

                payment_currency = result.get(
                    "payment_currency"
                )
                settlement_currency = result.get(
                    "settlement_currency"
                )
                reason = (
                    "Multiple settlement candidates require review."
                    if result_status == "DUPLICATE_SETTLEMENT"
                    else f"Payment currency {payment_currency} does not match settlement currency {settlement_currency}."
                )

                exception = ExceptionRecord(
                    source_run_id=run.run_id,
                    exception_id=(
                        f"EXC_{uuid4().hex[:12].upper()}"
                    ),
                    transaction_id=transaction_id,
                    exception_type=result_status,
                    severity="HIGH",
                    status="OPEN",
                    confidence=confidence,
                    description=reason,
                    created_at=datetime.now(UTC),
                )

                db.add(exception)
                db.flush()

                generate_evidence(
                    db=db,
                    exception=exception,
                )

                db.add(
                    AuditLog(
                        transaction_id=transaction_id,
                        actor="SYSTEM",
                        action="EXCEPTION_CREATED",
                        previous_state=None,
                        new_state="OPEN",
                        reason=reason,
                        confidence=confidence,
                        created_at=datetime.now(UTC),
                    )
                )

            # -------------------------------------------------
            # UNKNOWN STATUS
            # -------------------------------------------------

            else:
                raise ValueError(
                    "Unsupported reconciliation status: "
                    f"{result_status}"
                )

        # -----------------------------------------------------
        # 4. Flush all financial records
        # -----------------------------------------------------

        db.flush()

        # -----------------------------------------------------
        # 5. Complete reconciliation run
        # -----------------------------------------------------

        run = complete_reconciliation_run(
            db=db,
            run=run,
            total_records=len(results),
            matched_records=matched_count,
            exception_count=exception_count,
        )

        # Commit the complete financial processing atomically.
        db.commit()
        db.refresh(run)

        return run

    except Exception:
        # -----------------------------------------------------
        # 6. Roll back financial processing
        # -----------------------------------------------------

        db.rollback()
        if run_id is not None:
            raise

        # -----------------------------------------------------
        # 7. Reload persisted RUNNING run
        # -----------------------------------------------------

        run = get_reconciliation_run(
            db=db,
            run_id=run.run_id,
        )

        if run is None:
            raise RuntimeError(
                "Persisted reconciliation run could not be found "
                "after processing failure."
            )

        # -----------------------------------------------------
        # 8. Mark run as FAILED
        # -----------------------------------------------------

        try:
            fail_reconciliation_run(
                db=db,
                run=run,
            )

            db.commit()
            db.refresh(run)

        except Exception:
            db.rollback()

        raise
