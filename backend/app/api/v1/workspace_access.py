from fastapi import Depends, HTTPException, Request

from app.api.v1.accounts import Database, cookie_name, require_account, require_account_origin, session_token
from app.core.config import settings
from app.db.workspace import workspace_session
from app.models.ownership import DEMO_ORGANIZATION_ID

OPERATIONS_ROLES = frozenset({"owner", "admin", "analyst"})


def demo_enabled():
    return settings.app_env != "production" and settings.enable_synthetic_demo_api


def workspace_principal(request: Request, db: Database):
    if demo_enabled() and cookie_name() not in request.cookies:
        return {"organization_id": DEMO_ORGANIZATION_ID, "role": "analyst", "demo": True}
    return require_account(request, db)


def read_workspace(request: Request, account=Depends(workspace_principal)):
    digest = None if account.get("demo") else session_token(request)
    with workspace_session(account["organization_id"], digest) as db:
        db.info["workspace_role"] = account["role"]
        db.info["verified_actor_id"] = account.get("id")
        db.info["workspace_demo"] = account.get("demo", False)
        yield db


def operate_workspace(request: Request, account=Depends(workspace_principal)):
    if not account.get("demo") or "origin" in request.headers:
        require_account_origin(request)
    if account["role"] not in OPERATIONS_ROLES:
        raise HTTPException(403, "Reconciliation operations permission is required.")
    digest = None if account.get("demo") else session_token(request)
    with workspace_session(account["organization_id"], digest) as db:
        db.info["verified_actor_id"] = account.get("id")
        db.info["verified_session_digest"] = digest
        yield db


def legacy_demo_workspace(request: Request):
    if not demo_enabled() or cookie_name() in request.cookies:
        raise HTTPException(403, "Unverified reviews are available only in the local synthetic demo.")
    if "origin" in request.headers:
        require_account_origin(request)
    with workspace_session(DEMO_ORGANIZATION_ID) as db:
        yield db
