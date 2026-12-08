"""Buyer demand directory schemas, quantity parsing, and RBAC."""

from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import Float, Numeric

from app.modules.buyer_demands.models import BuyerDemandCommodity
from app.modules.buyer_demands.schemas import BuyerDemandCreateRequest, BuyerDemandUpdateRequest, parse_quintals
from app.modules.buyer_demands.service import corn_condition_match_values
from app.shared.permissions import ROLE_PERMISSIONS


def _payload(**overrides):
    data = {
        "name": "Ramesh Traders",
        "phone": "9876543210",
        "commodities": [
            {"commodity": "paddy", "quantity_quintals": "120.50", "requirement": "BPT lots"},
            {"commodity": "corn", "corn_condition": "both", "quantity_quintals": "40"},
        ],
    }
    data.update(overrides)
    return data


def test_quintals_parse_decimal_string():
    amount = parse_quintals("120.50")
    assert amount == Decimal("120.50")
    assert isinstance(amount, Decimal)


def test_quintals_reject_float():
    with pytest.raises(ValueError, match="not a float"):
        parse_quintals(120.5)


def test_create_rejects_float_quantity():
    with pytest.raises(ValidationError):
        BuyerDemandCreateRequest(
            **_payload(
                commodities=[{"commodity": "husk", "quantity_quintals": 12.5}],
            )
        )


def test_create_serializes_quantity_as_string():
    row = BuyerDemandCreateRequest(**_payload())
    dumped = row.model_dump(mode="json")
    quantities = {line["commodity"]: line["quantity_quintals"] for line in dumped["commodities"]}
    assert quantities["paddy"] == "120.50"
    assert quantities["corn"] == "40.00"
    assert isinstance(row.commodities[0].quantity_quintals, Decimal)


def test_corn_requires_condition():
    with pytest.raises(ValidationError, match="corn_condition"):
        BuyerDemandCreateRequest(**_payload(commodities=[{"commodity": "corn"}]))


def test_corn_condition_rejected_on_paddy():
    with pytest.raises(ValidationError, match="corn"):
        BuyerDemandCreateRequest(
            **_payload(commodities=[{"commodity": "paddy", "corn_condition": "wet"}])
        )


def test_duplicate_commodity_rejected():
    with pytest.raises(ValidationError, match="Duplicate"):
        BuyerDemandCreateRequest(
            **_payload(
                commodities=[
                    {"commodity": "husk"},
                    {"commodity": "husk", "requirement": "bagged"},
                ]
            )
        )


def test_empty_commodities_rejected():
    with pytest.raises(ValidationError):
        BuyerDemandCreateRequest(**_payload(commodities=[]))


def test_phone_normalized():
    row = BuyerDemandCreateRequest(**_payload(phone="+91 9876543210"))
    assert row.phone == "9876543210"


def test_update_omits_unset_commodities():
    row = BuyerDemandUpdateRequest(name="Updated trader")
    assert row.model_dump(exclude_unset=True) == {"name": "Updated trader"}


def test_corn_filter_includes_both():
    assert corn_condition_match_values("wet") == ("wet", "both")
    assert corn_condition_match_values("dry") == ("dry", "both")
    assert corn_condition_match_values("both") == ("both",)


def test_quantity_column_is_numeric():
    column = BuyerDemandCommodity.__table__.c.quantity_quintals
    assert isinstance(column.type, Numeric)
    assert column.type.precision == 12
    assert column.type.scale == 2
    for table in (BuyerDemandCommodity.__table__,):
        for col in table.columns:
            assert not isinstance(col.type, Float)


def test_permissions_follow_buyer_roles():
    owner = set(ROLE_PERMISSIONS["OWNER"])
    manager = set(ROLE_PERMISSIONS["MANAGER"])
    supervisor = set(ROLE_PERMISSIONS["SUPERVISOR"])
    agent = set(ROLE_PERMISSIONS["AGENT"])
    codes = {"buyer_demands:read", "buyer_demands:create", "buyer_demands:update", "buyer_demands:delete"}
    assert codes <= owner
    assert "buyer_demands:read" in manager
    assert "buyer_demands:create" in manager
    assert "buyer_demands:update" in manager
    assert "buyer_demands:delete" not in manager
    assert not any(code.endswith(":delete") for code in manager)
    assert "buyer_demands:read" in supervisor
    assert "buyer_demands:create" not in supervisor
    assert "buyer_demands:read" not in agent
