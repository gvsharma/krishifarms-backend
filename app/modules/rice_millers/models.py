"""Org-scoped rice millers and the terms they accept for paddy."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import AuditActorMixin, Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class RiceMiller(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    __tablename__ = "rice_millers"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    name_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    alternate_phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_person_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    village_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("villages.id"), nullable=True)
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(String(20), nullable=True)
    payment_terms_custom: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    credibility_rating: Mapped[str] = mapped_column(String(20), nullable=False, default="unrated")
    credibility_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    credibility_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    credibility_notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RiceMillerPaddyAcceptance(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    __tablename__ = "rice_miller_paddy_acceptances"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    miller_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("rice_millers.id"), nullable=False)
    crop_type_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("crop_types.id"), nullable=True
    )
    variety_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    variety_name_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class RiceMillerMoistureBand(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    __tablename__ = "rice_miller_moisture_bands"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    miller_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("rice_millers.id"), nullable=False)
    min_moisture_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    max_moisture_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)


class RiceMillerDeductionPattern(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    __tablename__ = "rice_miller_deduction_patterns"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    miller_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("rice_millers.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    basis: Mapped[str] = mapped_column(String(20), nullable=False)
    amount_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    rate_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    threshold_moisture_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    per_bag_kg: Mapped[Decimal | None] = mapped_column(Numeric(8, 3), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RiceMillerPayment(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    __tablename__ = "rice_miller_payments"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    miller_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("rice_millers.id"), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_mode_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("payment_modes.id"), nullable=True
    )
    reference_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes_te: Mapped[str | None] = mapped_column(Text, nullable=True)
