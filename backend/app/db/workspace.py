from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import event, text

from app.db.session import WorkspaceSessionLocal
from app.models.ownership import OrganizationOwned


@contextmanager
def workspace_session(organization_id: UUID, session_digest: bytes | None = None):
    """Bind each transaction, including those after a service commit."""
    if not isinstance(organization_id, UUID):
        raise TypeError("A verified organization UUID is required.")
    with WorkspaceSessionLocal(info={"organization_id": organization_id}) as db:
        @event.listens_for(db, "after_begin")
        def apply_scope(session, transaction, connection):
            if not transaction.nested:
                connection.execute(text("SET LOCAL ROLE razorrecon_workspace"))
                connection.execute(
                    text("SELECT set_config('razorrecon.organization_id', :organization, true)"),
                    {"organization": str(organization_id)},
                )
                connection.execute(
                    text("SELECT set_config('razorrecon.session_digest', :digest, true)"),
                    {"digest": session_digest.hex() if session_digest else ""},
                )

        @event.listens_for(db, "before_flush")
        def assign_ownership(session, flush_context, instances):
            for record in session.new:
                if isinstance(record, OrganizationOwned):
                    if record.organization_id not in (None, organization_id):
                        raise ValueError("Financial writes must belong to the active organization.")
                    record.organization_id = organization_id

        yield db
