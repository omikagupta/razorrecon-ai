from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func, select

from app.models.reconciliation import ReconciliationResult

ZERO = Decimal("0.00")
METRICS = ("total_expected_amount", "total_actual_settlement", "total_difference")


def latest_results(db):
    latest_ids = select(func.max(ReconciliationResult.id)).group_by(
        ReconciliationResult.organization_id, ReconciliationResult.transaction_id,
    )
    return db.query(ReconciliationResult).filter(ReconciliationResult.id.in_(latest_ids)).all()


def comparable_difference(result):
    if result.expected_currency and (
        result.status == "MISSING_SETTLEMENT" or result.actual_currency == result.expected_currency
    ):
        return result.difference
    return None


def currency_totals(results):
    totals = defaultdict(lambda: dict.fromkeys(METRICS, ZERO))
    unclassified_amounts = 0
    for result in results:
        if result.expected_amount is not None:
            if result.expected_currency:
                totals[result.expected_currency]["total_expected_amount"] += result.expected_amount
            else:
                unclassified_amounts += 1
        if result.actual_amount is not None:
            if result.actual_currency:
                totals[result.actual_currency]["total_actual_settlement"] += result.actual_amount
            else:
                unclassified_amounts += 1
        difference = comparable_difference(result)
        if difference is not None:
            totals[result.expected_currency]["total_difference"] += abs(difference)

    by_currency = {
        currency: {key: f"{amount:.2f}" for key, amount in metrics.items()}
        for currency, metrics in sorted(totals.items())
    }
    if not by_currency and not unclassified_amounts:
        legacy = dict.fromkeys(METRICS, "0.00")
    elif len(by_currency) == 1 and not unclassified_amounts:
        legacy = next(iter(by_currency.values()))
    else:
        legacy = dict.fromkeys(METRICS)
    return {**legacy, "by_currency": by_currency, "unclassified_amounts": unclassified_amounts}
