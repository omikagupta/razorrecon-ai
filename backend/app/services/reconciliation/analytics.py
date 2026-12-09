from sqlalchemy.orm import Session

from app.models.reconciliation import ExceptionRecord
from app.services.reconciliation.currency_totals import currency_totals, latest_results


def get_exception_analytics(db: Session) -> dict:
    """Return operational and financial analytics for exceptions."""

    exceptions = (
        db.query(ExceptionRecord)
        .order_by(ExceptionRecord.id)
        .all()
    )

    exposure = currency_totals(result for result in latest_results(db) if result.status != "MATCHED")

    total_exceptions = len(exceptions)

    open_count = 0
    resolved_count = 0
    escalated_count = 0

    severity_counts = {
        "LOW": 0,
        "MEDIUM": 0,
        "HIGH": 0,
        "CRITICAL": 0,
    }

    type_counts = {}

    for exception in exceptions:
        status = exception.status.upper()
        severity = exception.severity.upper()
        exception_type = exception.exception_type.upper()

        if status == "OPEN":
            open_count += 1
        elif status == "RESOLVED":
            resolved_count += 1
        elif status == "ESCALATED":
            escalated_count += 1

        if severity in severity_counts:
            severity_counts[severity] += 1

        type_counts[exception_type] = (
            type_counts.get(exception_type, 0) + 1
        )

    resolution_rate = (
        resolved_count / total_exceptions
        if total_exceptions
        else 0
    )

    return {
        "total_exceptions": total_exceptions,
        "open_exceptions": open_count,
        "resolved_exceptions": resolved_count,
        "escalated_exceptions": escalated_count,
        "resolution_rate": round(resolution_rate, 4),
        "severity_distribution": severity_counts,
        "exception_type_distribution": type_counts,
        "financial_exposure": exposure["total_difference"],
        "financial_exposure_by_currency": {
            currency: metrics["total_difference"] for currency, metrics in exposure["by_currency"].items()
        },
    }