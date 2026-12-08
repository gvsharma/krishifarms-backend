"""Request and response models for the rice miller finder.

Money fields are ``Decimal`` (NUMERIC), serialized as decimal strings so JSON
never carries a binary float.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator

from app.shared.schemas.audit_meta import AuditMetaMixin
from app.shared.validation.phone import normalize_indian_mobile_optional

PAYMENT_TERMS_PATTERN = "^(one_week|10_days|2_weeks|20_days|custom)$"
CREDIBILITY_PATTERN = "^(unrated|low|fair|good|excellent)$"
DEDUCTION_KIND_PATTERN = "^(moisture|bag_weight|quality|impurity|other)$"
DEDUCTION_BASIS_PATTERN = "^(per_quintal|percent|per_bag|flat)$"
PAYMENT_DIRECTION_PATTERN = "^(received|paid)$"
INR_BASES = frozenset({"per_quintal", "per_bag", "flat"})

_MONEY = Decimal("0.01")
_PCT = Decimal("0.01")
_KG = Decimal("0.001")


def _ser_decimal(value: Decimal) -> str:
    return format(value, "f")


DecimalOut = Annotated[Decimal, PlainSerializer(_ser_decimal, return_type=str, when_used="json")]


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _quantize(value: Decimal, places: Decimal, label: str) -> Decimal:
    quantized = value.quantize(places)
    if quantized != value:
        raise ValueError(f"{label} has too many decimal places")
    return quantized


def _money(value: Decimal, label: str = "Amount") -> Decimal:
    return _quantize(value, _MONEY, label)


def _pct(value: Decimal, label: str = "Percent") -> Decimal:
    return _quantize(value, _PCT, label)


class _Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PaddyAcceptanceWrite(BaseModel):
    crop_type_id: UUID | None = None
    variety_name: str | None = Field(default=None, max_length=120)
    variety_name_te: str | None = None
    notes: str | None = None

    @field_validator("variety_name", "variety_name_te", "notes")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @model_validator(mode="after")
    def variety_or_crop(self) -> PaddyAcceptanceWrite:
        if self.crop_type_id is None and not self.variety_name:
            raise ValueError("Provide crop_type_id or variety_name")
        return self


class PaddyAcceptanceUpdate(BaseModel):
    crop_type_id: UUID | None = None
    variety_name: str | None = Field(default=None, max_length=120)
    variety_name_te: str | None = None
    notes: str | None = None

    @field_validator("variety_name", "variety_name_te", "notes")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)


class PaddyAcceptanceResponse(AuditMetaMixin, _Orm):
    id: UUID
    miller_id: UUID
    crop_type_id: UUID | None
    crop_type_name: str | None = None
    crop_type_name_te: str | None = None
    variety_name: str | None
    variety_name_te: str | None
    notes: str | None


class MoistureBandWrite(BaseModel):
    min_moisture_pct: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    max_moisture_pct: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    notes: str | None = None
    notes_te: str | None = None

    @field_validator("min_moisture_pct", "max_moisture_pct")
    @classmethod
    def quantize_pct(cls, value: Decimal) -> Decimal:
        return _pct(value, "Moisture")

    @field_validator("notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @model_validator(mode="after")
    def ordered(self) -> MoistureBandWrite:
        if self.min_moisture_pct > self.max_moisture_pct:
            raise ValueError("min_moisture_pct cannot exceed max_moisture_pct")
        return self


class MoistureBandUpdate(BaseModel):
    min_moisture_pct: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    max_moisture_pct: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    notes: str | None = None
    notes_te: str | None = None

    @field_validator("min_moisture_pct", "max_moisture_pct")
    @classmethod
    def quantize_pct(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _pct(value, "Moisture")

    @field_validator("notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)


class MoistureBandResponse(AuditMetaMixin, _Orm):
    id: UUID
    miller_id: UUID
    min_moisture_pct: DecimalOut
    max_moisture_pct: DecimalOut
    notes: str | None
    notes_te: str | None


class DeductionPatternWrite(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    name_te: str | None = None
    kind: str = Field(pattern=DEDUCTION_KIND_PATTERN)
    basis: str = Field(pattern=DEDUCTION_BASIS_PATTERN)
    amount_inr: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    rate_percent: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    threshold_moisture_pct: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    per_bag_kg: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=3)
    notes: str | None = None
    notes_te: str | None = None
    is_active: bool = True

    @field_validator("name", "name_te", "notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("amount_inr")
    @classmethod
    def money_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _money(value)

    @field_validator("rate_percent", "threshold_moisture_pct")
    @classmethod
    def pct_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _pct(value)

    @field_validator("per_bag_kg")
    @classmethod
    def kg_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _quantize(value, _KG, "Per-bag kg")

    @model_validator(mode="after")
    def amounts_match_basis(self) -> DeductionPatternWrite:
        assert_deduction_amounts(self.basis, self.amount_inr, self.rate_percent)
        if not self.name:
            raise ValueError("name is required")
        return self


class DeductionPatternUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    name_te: str | None = None
    kind: str | None = Field(default=None, pattern=DEDUCTION_KIND_PATTERN)
    basis: str | None = Field(default=None, pattern=DEDUCTION_BASIS_PATTERN)
    amount_inr: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    rate_percent: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    threshold_moisture_pct: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    per_bag_kg: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=3)
    notes: str | None = None
    notes_te: str | None = None
    is_active: bool | None = None

    @field_validator("name", "name_te", "notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("amount_inr")
    @classmethod
    def money_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _money(value)

    @field_validator("rate_percent", "threshold_moisture_pct")
    @classmethod
    def pct_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _pct(value)

    @field_validator("per_bag_kg")
    @classmethod
    def kg_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _quantize(value, _KG, "Per-bag kg")


class DeductionPatternResponse(AuditMetaMixin, _Orm):
    id: UUID
    miller_id: UUID
    name: str
    name_te: str | None
    kind: str
    basis: str
    amount_inr: DecimalOut | None
    rate_percent: DecimalOut | None
    threshold_moisture_pct: DecimalOut | None
    per_bag_kg: DecimalOut | None
    notes: str | None
    notes_te: str | None
    is_active: bool


class PaymentWrite(BaseModel):
    paid_on: date
    direction: str = Field(pattern=PAYMENT_DIRECTION_PATTERN)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    payment_mode_id: UUID | None = None
    reference_no: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    notes_te: str | None = None

    @field_validator("amount")
    @classmethod
    def money_places(cls, value: Decimal) -> Decimal:
        return _money(value)

    @field_validator("reference_no", "notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)


class PaymentUpdate(BaseModel):
    paid_on: date | None = None
    direction: str | None = Field(default=None, pattern=PAYMENT_DIRECTION_PATTERN)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    payment_mode_id: UUID | None = None
    reference_no: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    notes_te: str | None = None

    @field_validator("amount")
    @classmethod
    def money_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _money(value)

    @field_validator("reference_no", "notes", "notes_te")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)


class PaymentResponse(AuditMetaMixin, _Orm):
    id: UUID
    miller_id: UUID
    paid_on: date
    direction: str
    amount: DecimalOut
    payment_mode_id: UUID | None
    payment_mode_name: str | None = None
    payment_mode_name_te: str | None = None
    reference_no: str | None
    notes: str | None
    notes_te: str | None


class RiceMillerWrite(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    alternate_phone: str | None = Field(default=None, max_length=15)
    contact_person: str | None = Field(default=None, max_length=200)
    contact_person_te: str | None = None
    email: str | None = Field(default=None, max_length=200)
    address: str | None = None
    address_te: str | None = None
    village_id: UUID | None = None
    gstin: str | None = Field(default=None, max_length=15)
    payment_terms: str | None = Field(default=None, pattern=PAYMENT_TERMS_PATTERN)
    payment_terms_custom: str | None = None
    payment_notes: str | None = None
    payment_notes_te: str | None = None
    credibility_rating: str = Field(default="unrated", pattern=CREDIBILITY_PATTERN)
    credibility_score: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    credibility_notes: str | None = None
    credibility_notes_te: str | None = None
    notes: str | None = None
    notes_te: str | None = None
    is_active: bool = True
    paddy_types: list[PaddyAcceptanceWrite] = Field(default_factory=list)
    moisture_bands: list[MoistureBandWrite] = Field(default_factory=list)
    deduction_patterns: list[DeductionPatternWrite] = Field(default_factory=list)
    payments: list[PaymentWrite] = Field(default_factory=list)

    @field_validator("phone", "alternate_phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_validator("gstin")
    @classmethod
    def validate_gstin(cls, value: str | None) -> str | None:
        return _normalize_gstin(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _normalize_email(value)

    @field_validator(
        "name",
        "name_te",
        "contact_person",
        "contact_person_te",
        "address",
        "address_te",
        "payment_terms_custom",
        "payment_notes",
        "payment_notes_te",
        "credibility_notes",
        "credibility_notes_te",
        "notes",
        "notes_te",
    )
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("credibility_score")
    @classmethod
    def score_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _pct(value, "Credibility score")

    @model_validator(mode="after")
    def custom_terms(self) -> RiceMillerWrite:
        assert_custom_terms(self.payment_terms, self.payment_terms_custom)
        return self


class RiceMillerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    name_te: str | None = None
    phone: str | None = Field(default=None, max_length=15)
    alternate_phone: str | None = Field(default=None, max_length=15)
    contact_person: str | None = Field(default=None, max_length=200)
    contact_person_te: str | None = None
    email: str | None = Field(default=None, max_length=200)
    address: str | None = None
    address_te: str | None = None
    village_id: UUID | None = None
    gstin: str | None = Field(default=None, max_length=15)
    payment_terms: str | None = Field(default=None, pattern=PAYMENT_TERMS_PATTERN)
    payment_terms_custom: str | None = None
    payment_notes: str | None = None
    payment_notes_te: str | None = None
    credibility_rating: str | None = Field(default=None, pattern=CREDIBILITY_PATTERN)
    credibility_score: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    credibility_notes: str | None = None
    credibility_notes_te: str | None = None
    notes: str | None = None
    notes_te: str | None = None
    is_active: bool | None = None

    @field_validator("phone", "alternate_phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile_optional(value)

    @field_validator("gstin")
    @classmethod
    def validate_gstin(cls, value: str | None) -> str | None:
        return _normalize_gstin(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _normalize_email(value)

    @field_validator(
        "name",
        "name_te",
        "contact_person",
        "contact_person_te",
        "address",
        "address_te",
        "payment_terms_custom",
        "payment_notes",
        "payment_notes_te",
        "credibility_notes",
        "credibility_notes_te",
        "notes",
        "notes_te",
    )
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("credibility_score")
    @classmethod
    def score_places(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _pct(value, "Credibility score")


class RiceMillerSummary(AuditMetaMixin):
    id: UUID
    name: str
    name_te: str | None
    phone: str | None
    alternate_phone: str | None
    contact_person: str | None
    contact_person_te: str | None
    village_id: UUID | None
    payment_terms: str | None
    payment_terms_custom: str | None
    credibility_rating: str
    credibility_score: DecimalOut | None
    is_active: bool
    paddy_labels: list[str]
    paddy_labels_te: list[str]
    moisture_min_pct: DecimalOut | None
    moisture_max_pct: DecimalOut | None
    deduction_pattern_count: int
    payments_received_inr: DecimalOut
    payments_paid_inr: DecimalOut


class RiceMillerDetail(RiceMillerSummary):
    email: str | None
    address: str | None
    address_te: str | None
    gstin: str | None
    payment_notes: str | None
    payment_notes_te: str | None
    credibility_notes: str | None
    credibility_notes_te: str | None
    notes: str | None
    notes_te: str | None
    paddy_types: list[PaddyAcceptanceResponse]
    moisture_bands: list[MoistureBandResponse]
    deduction_patterns: list[DeductionPatternResponse]
    payments: list[PaymentResponse]


class RiceMillerListResponse(BaseModel):
    items: list[RiceMillerSummary]
    total: int
    page: int
    page_size: int


class PaddyListResponse(BaseModel):
    items: list[PaddyAcceptanceResponse]


class MoistureListResponse(BaseModel):
    items: list[MoistureBandResponse]


class DeductionListResponse(BaseModel):
    items: list[DeductionPatternResponse]


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    received_inr: DecimalOut
    paid_inr: DecimalOut


def _normalize_gstin(value: str | None) -> str | None:
    cleaned = _blank_to_none(value)
    if cleaned is None:
        return None
    cleaned = cleaned.upper()
    if len(cleaned) != 15 or not cleaned.isalnum():
        raise ValueError("GSTIN must be 15 letters or digits")
    return cleaned


def _normalize_email(value: str | None) -> str | None:
    cleaned = _blank_to_none(value)
    if cleaned is None:
        return None
    if " " in cleaned or cleaned.count("@") != 1 or cleaned.startswith("@") or cleaned.endswith("@"):
        raise ValueError("Enter a valid email")
    return cleaned


def assert_custom_terms(payment_terms: str | None, payment_terms_custom: str | None) -> None:
    if payment_terms == "custom" and not (payment_terms_custom or "").strip():
        raise ValueError("payment_terms_custom is required when payment_terms is custom")


def assert_deduction_amounts(
    basis: str,
    amount_inr: Decimal | None,
    rate_percent: Decimal | None,
) -> None:
    if basis == "percent":
        if rate_percent is None:
            raise ValueError("rate_percent is required when basis is percent")
        if amount_inr is not None:
            raise ValueError("amount_inr does not apply when basis is percent")
        return
    if basis in INR_BASES:
        if amount_inr is None:
            raise ValueError("amount_inr is required for this deduction basis")
        if rate_percent is not None:
            raise ValueError("rate_percent applies only when basis is percent")
        return
    raise ValueError("Unknown deduction basis")


def assert_moisture_order(min_pct: Decimal, max_pct: Decimal) -> None:
    if min_pct > max_pct:
        raise ValueError("min_moisture_pct cannot exceed max_moisture_pct")
