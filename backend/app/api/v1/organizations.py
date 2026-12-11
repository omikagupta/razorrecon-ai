"""Account-side team management without a connection to the financial database."""

import secrets
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text

from app.api.v1.accounts import (
    ChallengeToken, Database, EmailRequest, deliver_challenge, digest, origin_check, rate_limit,
    require_account, require_identity, session_token, set_session_cookie,
)
from app.core.config import settings

router = APIRouter(prefix="/api/v1/organizations", tags=["Organizations"])
MemberRole = Literal["owner", "admin", "analyst", "reviewer", "auditor"]
InviteRole = Literal["admin", "analyst", "reviewer", "auditor"]
Principal = Annotated[dict, Depends(require_account)]
Identity = Annotated[dict, Depends(require_identity)]


class Rename(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


class Invite(EmailRequest):
    role: InviteRole


class RemoveMember(BaseModel):
    expected_role: MemberRole


class ChangeRole(RemoveMember):
    role: MemberRole


class Switch(BaseModel):
    organization_id: UUID


class Accept(BaseModel):
    token: ChallengeToken


ERRORS = {
    "unauthorized": (401, "Sign in to continue."),
    "forbidden": (403, "Your role does not allow this organization action."),
    "not_found": (404, "The selected team record was not found."),
    "invalid_invitation": (400, "This invitation is invalid or expired for the signed-in account."),
    "invalid_name": (422, "Use an organization name of 2 to 100 characters without control characters."),
    "last_owner": (409, "The organization must retain at least one owner."),
    "membership_changed": (409, "The membership changed. Reload the team before trying again."),
    "already_member": (409, "You already belong to this organization."),
    "limited": (429, "The invitation limit was reached. Try again later."),
}


def checked(data):
    if data is None:
        raise HTTPException(*ERRORS["unauthorized"])
    if isinstance(data, dict) and "error" in data:
        raise HTTPException(*ERRORS[data["error"]])
    return data


def read(db, request, view, after=None, before=None):
    data = checked(db.execute(text("""
        SELECT public.organization_read(:session,:view,:after,:before)
    """), {"session": session_token(request), "view": view, "after": after, "before": before}).scalar_one())
    if "items" in data:
        items = data["items"]
        data["items"] = items[:20]
        data["next_cursor"] = items[19]["id"] if len(items) > 20 else None
    return data


def write(db, request, command, *, subject=None, role=None, value=None, token=None):
    data = checked(db.execute(text("""
        SELECT public.organization_write(:session,:command,:subject,:role,:value,:invite)
    """), {"session": session_token(request), "command": command, "subject": subject,
           "role": role, "value": value, "invite": digest(token) if token else None}).scalar_one())
    db.commit()
    return data


@router.get("")
def list_organizations(request: Request, response: Response, db: Database, identity: Identity, after: UUID | None = None):
    response.headers["Cache-Control"] = "no-store"
    return read(db, request, "workspaces", after)


@router.post("/switch", status_code=204, dependencies=origin_check)
def switch(data: Switch, request: Request, response: Response, db: Database, identity: Identity):
    replacement = secrets.token_urlsafe(32)
    expiry = db.execute(text("SELECT public.rotate_workspace_session(:old,:new,:target)"), {
        "old": session_token(request), "new": digest(replacement), "target": data.organization_id,
    }).scalar_one()
    if expiry is None:
        raise HTTPException(403, "The selected organization is unavailable.")
    db.commit()
    set_session_cookie(response, replacement, max(1, int((expiry - datetime.now(UTC)).total_seconds())))


@router.get("/settings")
def view_settings(request: Request, response: Response, db: Database, account: Principal):
    response.headers["Cache-Control"] = "no-store"
    return read(db, request, "settings")


@router.patch("/settings", dependencies=origin_check)
def rename(data: Rename, request: Request, db: Database, account: Principal):
    return write(db, request, "rename", value=data.name)


@router.get("/members")
def members(request: Request, response: Response, db: Database, account: Principal, after: UUID | None = None):
    response.headers["Cache-Control"] = "no-store"
    return read(db, request, "members", after)


@router.patch("/members/{member_id}", dependencies=origin_check)
def change_role(member_id: UUID, data: ChangeRole, request: Request, db: Database, account: Principal):
    return write(db, request, "role", subject=member_id, role=data.role, value=data.expected_role)


@router.delete("/members/{member_id}", dependencies=origin_check)
def remove_member(member_id: UUID, data: RemoveMember, request: Request, db: Database, account: Principal):
    return write(db, request, "remove", subject=member_id, value=data.expected_role)


@router.get("/events")
def events(request: Request, response: Response, db: Database, account: Principal,
           before: Annotated[int | None, Query(gt=0, le=9223372036854775807)] = None):
    response.headers["Cache-Control"] = "no-store"
    return read(db, request, "events", before=before)


@router.get("/invitations")
def invitations(request: Request, response: Response, db: Database, account: Principal, after: UUID | None = None):
    response.headers["Cache-Control"] = "no-store"
    return read(db, request, "invitations", after)


def send_invitation(db, request, account, background, command, subject, *, role=None, email=None):
    if account["role"] not in {"owner", "admin"}:
        raise HTTPException(*ERRORS["forbidden"])
    if not settings.account_smtp_host or not settings.account_smtp_from:
        raise HTTPException(503, "Invitation email delivery is unavailable.")
    rate_limit(db, request, "organization-invitations", str(account["organization_id"]))
    token = secrets.token_urlsafe(32)
    result = write(db, request, command, subject=subject, role=role, value=email, token=token)
    if recipient := result.get("deliver_to"):
        background.add_task(deliver_challenge, recipient, "accept-invitation", token)
    return {"message": "If the invitation is eligible, an email will be sent."}


@router.post("/invitations", status_code=202, dependencies=origin_check)
def invite(data: Invite, request: Request, background: BackgroundTasks, db: Database, account: Principal):
    return send_invitation(db, request, account, background, "invite", uuid4(), role=data.role, email=data.email.casefold())


@router.post("/invitations/{invitation_id}/resend", status_code=202, dependencies=origin_check)
def resend(invitation_id: UUID, request: Request, background: BackgroundTasks, db: Database, account: Principal):
    return send_invitation(db, request, account, background, "resend", invitation_id)


@router.delete("/invitations/{invitation_id}", dependencies=origin_check)
def revoke(invitation_id: UUID, request: Request, db: Database, account: Principal):
    return write(db, request, "revoke_invite", subject=invitation_id)


@router.post("/invitations/accept", dependencies=origin_check)
def accept(data: Accept, request: Request, db: Database, identity: Identity):
    rate_limit(db, request, "accept-organization-invitation", str(identity["id"]))
    return write(db, request, "accept", token=data.token)
