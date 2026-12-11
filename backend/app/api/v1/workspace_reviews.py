"""Scoped review endpoint for explicitly enrolled reviewers."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from app.api.v1.accounts import require_account, require_account_origin, session_token
from app.db.workspace import workspace_session
from app.models.reconciliation import ExceptionRecord
from app.services.reconciliation.exception_service import ExceptionService

router = APIRouter(prefix="/api/v1/workspace/exceptions", tags=["Workspace reviews"])


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["APPROVE", "REJECT", "ESCALATE"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def require_reviewer(account: Annotated[dict, Depends(require_account)]):
    if account["role"] != "reviewer":
        raise HTTPException(403, "Reviewer permission is required.")
    return account


def review_workspace(request: Request, account=Depends(require_reviewer)):
    with workspace_session(account["organization_id"], session_token(request)) as db:
        yield db


@router.post("/{exception_id}/review", dependencies=[Depends(require_account_origin)])
def review_exception(
    exception_id: Annotated[str, Path(max_length=100)],
    decision: ReviewDecision,
    account: Annotated[dict, Depends(require_reviewer)],
    db: Annotated[Session, Depends(review_workspace)],
):
    exception = (
        db.query(ExceptionRecord)
        .filter(
            ExceptionRecord.exception_id == exception_id,
            ExceptionRecord.organization_id == account["organization_id"],
        )
        .with_for_update()
        .first()
    )
    if exception is None:
        raise HTTPException(404, "Exception not found.")
    if exception.status != "OPEN":
        raise HTTPException(409, "Only open exceptions can be reviewed.")

    result = ExceptionService(db).review_exception(
        exception=exception,
        reviewer=str(account["id"]),
        action=decision.action,
        reason=decision.reason,
        verified_actor_id=account["id"],
    )
    return {
        "exception_id": exception_id,
        "actor_id": account["id"],
        "previous_state": result["previous_state"],
        "new_state": result["new_state"],
    }
