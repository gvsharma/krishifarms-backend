"""Rice miller finder: money stays Decimal, search terms validate, RBAC matches buyers."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.modules.rice_millers.schemas import (
    DeductionPatternWrite,
    MoistureBandWrite,
    PaddyAcceptanceWrite,
    PaymentWrite,
    RiceMillerWrite,
)
from app.modules.rice_millers.service import payment_totals
from app.shared.permissions import ROLE_PERMISSIONS, SYSTEM_PERMISSIONS


def test_payment_totals_stay_decimal():
    rows = [
        SimpleNamespace(direction="received", amount=Decimal("1500.50")),
        SimpleNamespace(direction="received", amount=Decimal("20.25")),
        SimpleNamespace(direction="paid", amount=Decimal("100.00")),
    ]
    received, paid = payment_totals(rows)
    assert received == Decimal("1520.75")
    assert paid == Decimal("100.00")
    assert isinstance(received, Decimal)
    assert isinstance(paid, Decimal)


def test_create_miller_accepts_decimal_money_and_nested_terms():
    row = RiceMillerWrite(
        name="  Sri Lakshmi Mill  ",
        phone="9876543210",
        payment_terms="custom",
        payment_terms_custom="70% on delivery, balance in 15 days",
        credibility_rating="good",
        credibility_score="82.50",
        paddy_types=[{"variety_name": "BPT 5204", "variety_name_te": "బిపిటి 5204"}],
        moisture_bands=[{"min_moisture_pct": "14.00", "max_moisture_pct": "17.50"}],
        deduction_patterns=[
            {
                "name": "Moisture above 17%",
                "kind": "moisture",
                "basis": "per_quintal",
                "amount_inr": "40.00",
                "threshold_moisture_pct": "17.00",
            }
        ],
        payments=[
            {"paid_on": "2026-11-01", "direction": "received", "amount": "25000.50"},
        ],
    )
    assert row.name == "Sri Lakshmi Mill"
    assert row.phone == "9876543210"
    assert row.credibility_score == Decimal("82.50")
    assert isinstance(row.payments[0].amount, Decimal)
    assert row.payments[0].amount == Decimal("25000.50")
    assert row.deduction_patterns[0].amount_inr == Decimal("40.00")
    dumped = row.model_dump(mode="json")
    assert dumped["payments"][0]["amount"] == "25000.50"
    assert isinstance(dumped["payments"][0]["amount"], str)


def test_custom_payment_terms_require_text():
    with pytest.raises(ValidationError):
        RiceMillerWrite(name="Mill", payment_terms="custom")


def test_percent_deduction_rejects_rupee_amount():
    with pytest.raises(ValidationError):
        DeductionPatternWrite(
            name="Quality cut",
            kind="quality",
            basis="percent",
            amount_inr="10.00",
            rate_percent="1.50",
        )


def test_inr_deduction_requires_amount():
    with pytest.raises(ValidationError):
        DeductionPatternWrite(name="Bag kata", kind="bag_weight", basis="per_bag", rate_percent="1.00")


def test_moisture_band_must_be_ordered():
    with pytest.raises(ValidationError):
        MoistureBandWrite(min_moisture_pct="18.00", max_moisture_pct="14.00")


def test_paddy_needs_variety_or_crop():
    with pytest.raises(ValidationError):
        PaddyAcceptanceWrite()


def test_payment_amount_must_be_positive_decimal():
    with pytest.raises(ValidationError):
        PaymentWrite(paid_on="2026-12-01", direction="received", amount="0")
    row = PaymentWrite(paid_on="2026-12-01", direction="paid", amount="10.5")
    assert row.amount == Decimal("10.50")


def test_extra_money_precision_is_rejected():
    with pytest.raises(ValidationError):
        PaymentWrite(paid_on="2026-12-01", direction="received", amount="10.555")


def test_rice_miller_permissions_follow_buyer_rbac():
    system = {code for code, _ in SYSTEM_PERMISSIONS}
    assert "rice_millers:read" in system
    assert "rice_millers:delete" in system
    owner = set(ROLE_PERMISSIONS["OWNER"])
    manager = set(ROLE_PERMISSIONS["MANAGER"])
    supervisor = set(ROLE_PERMISSIONS["SUPERVISOR"])
    assert {"rice_millers:read", "rice_millers:create", "rice_millers:update", "rice_millers:delete"} <= owner
    assert "rice_millers:read" in manager
    assert "rice_millers:create" in manager
    assert "rice_millers:update" in manager
    assert "rice_millers:delete" not in manager
    assert not any(code.endswith(":delete") for code in manager)
    assert "rice_millers:read" in supervisor
    assert "rice_millers:create" not in supervisor
    assert "rice_millers:update" not in supervisor
