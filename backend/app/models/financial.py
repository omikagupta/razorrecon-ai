from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.models.ownership import OrganizationOwned


class Merchant(OrganizationOwned, Base):
    __tablename__ = "merchants"
    __table_args__ = (UniqueConstraint("organization_id", "merchant_id", name="uq_merchants_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class Order(OrganizationOwned, Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("organization_id", "order_id", name="uq_orders_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    merchant_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class Payment(OrganizationOwned, Base):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("organization_id", "payment_id", name="uq_payments_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    order_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    merchant_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    payment_timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )


class Settlement(OrganizationOwned, Base):
    __tablename__ = "settlements"
    __table_args__ = (UniqueConstraint("organization_id", "settlement_id", name="uq_settlements_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    settlement_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    merchant_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
    )
    settlement_timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )


class Refund(OrganizationOwned, Base):
    __tablename__ = "refunds"
    __table_args__ = (UniqueConstraint("organization_id", "refund_id", name="uq_refunds_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    refund_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    order_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    refund_timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )


class Fee(OrganizationOwned, Base):
    __tablename__ = "fees"
    __table_args__ = (UniqueConstraint("organization_id", "fee_id", name="uq_fees_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fee_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    fee_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class Adjustment(OrganizationOwned, Base):
    __tablename__ = "adjustments"
    __table_args__ = (UniqueConstraint("organization_id", "adjustment_id", name="uq_adjustments_organization_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    adjustment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    adjustment_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
