"""Vendor directory schemas, money parsing, and RBAC."""

from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import Float, Numeric

from app.modules.vendors.models import Vendor
from app.modules.vendors.schemas import VendorCreateRequest, VendorUpdateRequest, parse_inr
from app.modules.vendors.service import buys_match_values
from app.shared.permissions import ROLE_PERMISSIONS


def _payload(**overrides):
    data = {
        "name": "Sri Lakshmi Husk",
        "buys": "husk",
        "objective": "Boiler fuel for a rice mill",
        "requirements": "Dry bagged husk, 50 quintal lots",
        "payment_mode_id": str(uuid4()),
        "typical_rate_inr": "850.50",
    }
    data.update(overrides)
    return data


def test_inr_parses_decimal_string():
    amount = parse_inr("850.50")
    assert amount == Decimal("850.50")
    assert isinstance(amount, Decimal)


def test_inr_rejects_float():
    with pytest.raises(ValueError, match="not a float"):
        parse_inr(850.5)


def test_create_schema_rejects_float_rate():
    with pytest.raises(ValidationError):
        VendorCreateRequest(**_payload(typical_rate_inr=850.5))


def test_create_schema_serializes_rate_as_string():
    row = VendorCreateRequest(**_payload())
    dumped = row.model_dump(mode="json")
    assert dumped["typical_rate_inr"] == "850.50"
    assert isinstance(row.typical_rate_inr, Decimal)


def test_update_omits_unset_rate():
    row = VendorUpdateRequest(name="Updated mill")
    dumped = row.model_dump(exclude_unset=True)
    assert dumped == {"name": "Updated mill"}


def test_create_schema_rejects_extra_decimal_places():
    with pytest.raises(ValidationError):
        VendorCreateRequest(**_payload(typical_rate_inr="850.555"))


def test_phone_normalized():
    row = VendorCreateRequest(**_payload(phone="9876543210", alternate_phone="+91 9123456789"))
    assert row.phone == "9876543210"
    assert row.alternate_phone == "9123456789"


def test_buys_filter_includes_both():
    assert buys_match_values("husk") == ("husk", "both")
    assert buys_match_values("brokered_rice") == ("brokered_rice", "both")
    assert buys_match_values("both") == ("both",)


def test_vendor_money_column_is_numeric():
    column = Vendor.__table__.c.typical_rate_inr
    assert isinstance(column.type, Numeric)
    assert column.type.precision == 14
    assert column.type.scale == 2
    for col in Vendor.__table__.columns:
        assert not isinstance(col.type, Float)


def test_vendor_permissions_follow_buyer_roles():
    owner = set(ROLE_PERMISSIONS["OWNER"])
    manager = set(ROLE_PERMISSIONS["MANAGER"])
    supervisor = set(ROLE_PERMISSIONS["SUPERVISOR"])
    agent = set(ROLE_PERMISSIONS["AGENT"])
    assert {"vendors:read", "vendors:create", "vendors:update", "vendors:delete"} <= owner
    assert "vendors:read" in manager
    assert "vendors:create" in manager
    assert "vendors:update" in manager
    assert "vendors:delete" not in manager
    assert not any(code.endswith(":delete") for code in manager)
    assert "vendors:read" in supervisor
    assert "vendors:create" not in supervisor
    assert "vendors:read" not in agent
