from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import AuditActorMixin, Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

COMMODITIES = ("paddy", "husk", "broken_rice", "paddy_waste", "corn")
CORN_CONDITIONS = ("wet", "dry", "both")


class BuyerDemand(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    """Person or firm seeking one or more paddy or corn commodities."""

    __tablename__ = "buyer_demands"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    name_te: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    village_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("villages.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    commodities: Mapped[list["BuyerDemandCommodity"]] = relationship(
        back_populates="demand",
        cascade="save-update, merge",
        order_by="BuyerDemandCommodity.commodity",
    )


class BuyerDemandCommodity(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditActorMixin, SoftDeleteMixin):
    """One commodity a seeker wants, with optional quintals and a requirement note."""

    __tablename__ = "buyer_demand_commodities"

    org_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    buyer_demand_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("buyer_demands.id"), nullable=False
    )
    commodity: Mapped[str] = mapped_column(String(20), nullable=False)
    corn_condition: Mapped[str | None] = mapped_column(String(10), nullable=True)
    quantity_quintals: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    requirement: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirement_te: Mapped[str | None] = mapped_column(Text, nullable=True)

    demand: Mapped[BuyerDemand] = relationship(back_populates="commodities")
