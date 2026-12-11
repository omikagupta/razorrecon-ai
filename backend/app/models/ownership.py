from uuid import UUID

from sqlalchemy import Uuid
from sqlalchemy.orm import Mapped, mapped_column

DEMO_ORGANIZATION_ID = UUID("00000000-0000-4000-8000-000000000001")


class OrganizationOwned:
    # Legacy fixture and administrative model construction targets the demo.
    # Request and CLI sessions stamp ownership before any SQL is issued.
    organization_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, default=DEMO_ORGANIZATION_ID)


def assert_organization(db, record: OrganizationOwned):
    organization_id = db.info.get("organization_id")
    if organization_id is not None and record.organization_id != organization_id:
        raise ValueError("The record is outside the active organization.")
