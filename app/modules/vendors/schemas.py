from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, field_serializer, field_validator

from app.shared.schemas.audit_meta import AuditMetaMixin
from app.shared.validation.phone import normalize_indian_mobile_optional

BUYS_PATTERN = "^(husk|brokered_rice|both)$"
RELIABILITY_PATTERN = "^(high|medium|low|unknown)$"
_TWOPLACES = Decimal("0.01")
_MAX_INR = Decimal("1000000000000")


def parse_inr(value: object) -> Decimal | None:
    """Parse an INR amount into Decimal. Rejects float so money never uses binary float."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("INR amounts must be a decimal string such as \"1250.50\", not a float")
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, int):
        amount = Decimal(value)
    elif isinstance(value, str):
        raw = value.strip()
        if any(ch in raw for ch in "eE"):
            raise ValueError("INR amounts must be a plain decimal string")
        try:
            amount = Decimal(raw)
        except Exception as exc:
            raise ValueError("INR amounts must be a decimal string such as \"1250.50\"") from exc
    else:
        raise ValueError("INR amounts must be a decimal string such as \"1250.50\"")
    if amount < 0:
        raise ValueError("INR amount cannot be negative")
    if amount >= _MAX_INR:
        raise ValueError("INR amount exceeds NUMERIC(14,2)")
    quantized = amount.quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    if quantized != amount:
        raise ValueError("INR amounts allow at most 2 decimal places")
    return quantized


InrAmount = Annotated[Decimal, BeforeValidator(parse_inr)]


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _ser_inr(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.quantize(_TWOPLACES, rounding=ROUND_HALF_UP), "f")


class VendorCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    alternate_phone: str | None = Field(default=None, max_length=15)
    email: EmailStr | None = None
    contact_person: str | None = Field(default=None, max_length=200)
    address: str | None = None
    village_id: UUID | None = None
    gstin: str | None = Field(default=None, max_length=20)
    buys: str = Field(pattern=BUYS_PATTERN)
    objective: str = Field(min_length=1)
    objective_te: str | None = None
    reliability: str = Field(default="unknown", pattern=RELIABILITY_PATTERN)
    payment_mode_id: UUID
    typical_rate_inr: InrAmount | None = None
    requirements: str = Field(min_length=1)
    requirements_te: str | None = None
    notes: str | None = None
    is_active: bool = True

    @field_validator(
        "name",
        "name_te",
        "contact_person",
        "address",
        "gstin",
        "objective",
        "objective_te",
        "requirements",
        "requirements_te",
        "notes",
        mode="before",
    )
    @classmethod
    def strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("email", mode="before")
    @classmethod
    def blank_email(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("phone", "alternate_phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_serializer("typical_rate_inr")
    def serialize_rate(self, value: Decimal | None) -> str | None:
        return _ser_inr(value)


class VendorUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    alternate_phone: str | None = Field(default=None, max_length=15)
    email: EmailStr | None = None
    contact_person: str | None = Field(default=None, max_length=200)
    address: str | None = None
    village_id: UUID | None = None
    gstin: str | None = Field(default=None, max_length=20)
    buys: str | None = Field(default=None, pattern=BUYS_PATTERN)
    objective: str | None = Field(default=None, min_length=1)
    objective_te: str | None = None
    reliability: str | None = Field(default=None, pattern=RELIABILITY_PATTERN)
    payment_mode_id: UUID | None = None
    typical_rate_inr: InrAmount | None = None
    requirements: str | None = Field(default=None, min_length=1)
    requirements_te: str | None = None
    notes: str | None = None
    is_active: bool | None = None

    @field_validator(
        "name",
        "name_te",
        "contact_person",
        "address",
        "gstin",
        "objective",
        "objective_te",
        "requirements",
        "requirements_te",
        "notes",
        mode="before",
    )
    @classmethod
    def strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("email", mode="before")
    @classmethod
    def blank_email(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("phone", "alternate_phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_serializer("typical_rate_inr")
    def serialize_rate(self, value: Decimal | None) -> str | None:
        return _ser_inr(value)


class VendorResponse(AuditMetaMixin):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    name_te: str | None
    phone: str | None
    alternate_phone: str | None
    email: str | None
    contact_person: str | None
    address: str | None
    village_id: UUID | None
    village_name: str | None = None
    gstin: str | None
    buys: str
    objective: str
    objective_te: str | None
    reliability: str
    payment_mode_id: UUID
    payment_mode_name: str | None = None
    payment_mode_code: str | None = None
    typical_rate_inr: Decimal | None
    requirements: str
    requirements_te: str | None
    notes: str | None
    is_active: bool

    @field_serializer("typical_rate_inr")
    def serialize_rate(self, value: Decimal | None) -> str | None:
        return _ser_inr(value)


class VendorListResponse(BaseModel):
    items: list[VendorResponse]
    total: int
    page: int
    page_size: int
