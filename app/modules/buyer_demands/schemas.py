from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_serializer, field_validator

from app.modules.buyer_demands.models import COMMODITIES, CORN_CONDITIONS
from app.shared.schemas.audit_meta import AuditMetaMixin
from app.shared.validation.phone import normalize_indian_mobile_optional

COMMODITY_PATTERN = "^(" + "|".join(COMMODITIES) + ")$"
CORN_CONDITION_PATTERN = "^(" + "|".join(CORN_CONDITIONS) + ")$"
_TWOPLACES = Decimal("0.01")
_MAX_QUINTALS = Decimal("10000000000")


def parse_quintals(value: object) -> Decimal | None:
    """Parse a quintal quantity into Decimal. Rejects float so it never uses binary float."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError('Quantity must be a decimal string such as "120.50", not a float')
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, int):
        amount = Decimal(value)
    elif isinstance(value, str):
        raw = value.strip()
        if any(ch in raw for ch in "eE"):
            raise ValueError("Quantity must be a plain decimal string")
        try:
            amount = Decimal(raw)
        except Exception as exc:
            raise ValueError('Quantity must be a decimal string such as "120.50"') from exc
    else:
        raise ValueError('Quantity must be a decimal string such as "120.50"')
    if amount < 0:
        raise ValueError("Quantity cannot be negative")
    if amount >= _MAX_QUINTALS:
        raise ValueError("Quantity exceeds NUMERIC(12,2)")
    quantized = amount.quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    if quantized != amount:
        raise ValueError("Quantity allows at most 2 decimal places")
    return quantized


Quintals = Annotated[Decimal | None, BeforeValidator(parse_quintals)]


def _ser_quintals(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.quantize(_TWOPLACES, rounding=ROUND_HALF_UP), "f")


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


class BuyerDemandCommodityInput(BaseModel):
    commodity: str = Field(pattern=COMMODITY_PATTERN)
    corn_condition: str | None = Field(default=None, pattern=CORN_CONDITION_PATTERN)
    quantity_quintals: Quintals = None
    requirement: str | None = None
    requirement_te: str | None = None

    @field_validator("requirement", "requirement_te", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_serializer("quantity_quintals", when_used="json")
    def serialize_quantity(self, value: Decimal | None) -> str | None:
        return _ser_quintals(value)


def _validate_commodity_lines(lines: list[BuyerDemandCommodityInput]) -> list[BuyerDemandCommodityInput]:
    seen: set[str] = set()
    for line in lines:
        if line.commodity in seen:
            raise ValueError(f"Duplicate commodity: {line.commodity}")
        seen.add(line.commodity)
        if line.commodity == "corn":
            if line.corn_condition not in CORN_CONDITIONS:
                raise ValueError("Corn requires corn_condition of wet, dry, or both")
        elif line.corn_condition is not None:
            raise ValueError("corn_condition applies only to corn")
    return lines


class BuyerDemandCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    gstin: str | None = Field(default=None, max_length=20)
    contact_person: str | None = Field(default=None, max_length=200)
    address: str | None = None
    village_id: UUID | None = None
    notes: str | None = None
    is_active: bool = True
    commodities: list[BuyerDemandCommodityInput] = Field(min_length=1)

    @field_validator("name", "name_te", "gstin", "contact_person", "address", "notes", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_validator("commodities")
    @classmethod
    def validate_commodities(cls, value: list[BuyerDemandCommodityInput]) -> list[BuyerDemandCommodityInput]:
        return _validate_commodity_lines(value)


class BuyerDemandUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    gstin: str | None = Field(default=None, max_length=20)
    contact_person: str | None = Field(default=None, max_length=200)
    address: str | None = None
    village_id: UUID | None = None
    notes: str | None = None
    is_active: bool | None = None
    commodities: list[BuyerDemandCommodityInput] | None = Field(default=None, min_length=1)

    @field_validator("name", "name_te", "gstin", "contact_person", "address", "notes", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_validator("commodities")
    @classmethod
    def validate_commodities(
        cls, value: list[BuyerDemandCommodityInput] | None
    ) -> list[BuyerDemandCommodityInput] | None:
        if value is None:
            return None
        return _validate_commodity_lines(value)


class BuyerDemandCommodityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    commodity: str
    corn_condition: str | None
    quantity_quintals: Decimal | None
    requirement: str | None
    requirement_te: str | None

    @field_serializer("quantity_quintals", when_used="json")
    def serialize_quantity(self, value: Decimal | None) -> str | None:
        return _ser_quintals(value)


class BuyerDemandResponse(AuditMetaMixin):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    name_te: str | None
    phone: str | None
    gstin: str | None
    contact_person: str | None
    address: str | None
    village_id: UUID | None
    village_name: str | None = None
    notes: str | None
    is_active: bool
    commodities: list[BuyerDemandCommodityResponse]


class BuyerDemandListResponse(BaseModel):
    items: list[BuyerDemandResponse]
    total: int
    page: int
    page_size: int
