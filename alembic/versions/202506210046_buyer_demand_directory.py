"""Buyer-demand directory: people seeking paddy, husk, broken rice, waste, or corn.

Branches from main head ``202506210043``. Revisions ``202506210044`` and
``202506210045`` belong to the open vendor and rice-miller pull requests and
are not dependencies of this migration.
"""

from typing import Sequence, Union
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migration_utils import apply_updated_at_trigger, audit_columns, org_fk

revision: str = "202506210046"
down_revision: Union[str, None] = "202506210043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BUYER_DEMAND_PERMISSIONS = [
    ("buyer_demands:read", "View buyer demand directory", "buyer_demands"),
    ("buyer_demands:create", "Create buyer demand entries", "buyer_demands"),
    ("buyer_demands:update", "Update buyer demand entries", "buyer_demands"),
    ("buyer_demands:delete", "Delete buyer demand entries", "buyer_demands"),
]

BUYER_DEMAND_ROLE_GRANTS = {
    "OWNER": [code for code, _, _ in BUYER_DEMAND_PERMISSIONS],
    "MANAGER": ["buyer_demands:read", "buyer_demands:create", "buyer_demands:update"],
    "SUPERVISOR": ["buyer_demands:read"],
}


def _grant_permissions(conn, org_id: str) -> None:
    for role_code, perm_codes in BUYER_DEMAND_ROLE_GRANTS.items():
        role_row = conn.execute(
            sa.text("SELECT id FROM roles WHERE org_id = :org_id AND code = :code"),
            {"org_id": org_id, "code": role_code},
        ).fetchone()
        if not role_row:
            continue
        role_id = str(role_row.id)
        for code in perm_codes:
            perm_row = conn.execute(
                sa.text("SELECT id FROM permissions WHERE code = :code"),
                {"code": code},
            ).fetchone()
            if not perm_row:
                continue
            conn.execute(
                sa.text(
                    """
                    INSERT INTO role_permissions (role_id, permission_id)
                    VALUES (:role_id, :permission_id)
                    ON CONFLICT DO NOTHING
                    """
                ),
                {"role_id": role_id, "permission_id": str(perm_row.id)},
            )


def upgrade() -> None:
    op.create_table(
        "buyer_demands",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=15), nullable=True),
        sa.Column("gstin", sa.String(length=20), nullable=True),
        sa.Column("contact_person", sa.String(length=200), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["village_id"], ["villages.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_buyer_demands_org_id", "buyer_demands", ["org_id"])
    op.create_index(
        "ix_buyer_demands_org_active",
        "buyer_demands",
        ["org_id", "is_active"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    apply_updated_at_trigger("buyer_demands")

    op.create_table(
        "buyer_demand_commodities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("buyer_demand_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("commodity", sa.String(length=20), nullable=False),
        sa.Column("corn_condition", sa.String(length=10), nullable=True),
        sa.Column("quantity_quintals", sa.Numeric(12, 2), nullable=True),
        sa.Column("requirement", sa.Text(), nullable=True),
        sa.Column("requirement_te", sa.Text(), nullable=True),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["buyer_demand_id"], ["buyer_demands.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "commodity IN ('paddy', 'husk', 'broken_rice', 'paddy_waste', 'corn')",
            name="ck_buyer_demand_commodities_commodity",
        ),
        sa.CheckConstraint(
            "(commodity = 'corn' AND corn_condition IN ('wet', 'dry', 'both')) "
            "OR (commodity <> 'corn' AND corn_condition IS NULL)",
            name="ck_buyer_demand_commodities_corn",
        ),
        sa.CheckConstraint(
            "quantity_quintals IS NULL OR quantity_quintals >= 0",
            name="ck_buyer_demand_commodities_quantity_non_negative",
        ),
    )
    op.create_index("ix_buyer_demand_commodities_org_id", "buyer_demand_commodities", ["org_id"])
    op.create_index(
        "ix_buyer_demand_commodities_org_commodity_active",
        "buyer_demand_commodities",
        ["org_id", "commodity"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_buyer_demand_commodities_active",
        "buyer_demand_commodities",
        ["buyer_demand_id", "commodity"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    apply_updated_at_trigger("buyer_demand_commodities")

    conn = op.get_bind()
    for code, description, module in BUYER_DEMAND_PERMISSIONS:
        conn.execute(
            sa.text(
                """
                INSERT INTO permissions (id, code, description, module)
                VALUES (:id, :code, :description, :module)
                ON CONFLICT (code) DO UPDATE
                SET description = EXCLUDED.description, module = EXCLUDED.module
                """
            ),
            {"id": str(uuid4()), "code": code, "description": description, "module": module},
        )
    for org_row in conn.execute(sa.text("SELECT id FROM organizations")).fetchall():
        _grant_permissions(conn, str(org_row.id))


def downgrade() -> None:
    conn = op.get_bind()
    codes = [code for code, _, _ in BUYER_DEMAND_PERMISSIONS]
    conn.execute(
        sa.text(
            """
            DELETE FROM role_permissions
            WHERE permission_id IN (SELECT id FROM permissions WHERE code = ANY(:codes))
            """
        ),
        {"codes": codes},
    )
    conn.execute(sa.text("DELETE FROM permissions WHERE code = ANY(:codes)"), {"codes": codes})

    op.execute("DROP TRIGGER IF EXISTS trg_buyer_demand_commodities_updated_at ON buyer_demand_commodities;")
    op.drop_index("uq_buyer_demand_commodities_active", table_name="buyer_demand_commodities")
    op.drop_index("ix_buyer_demand_commodities_org_commodity_active", table_name="buyer_demand_commodities")
    op.drop_index("ix_buyer_demand_commodities_org_id", table_name="buyer_demand_commodities")
    op.drop_table("buyer_demand_commodities")

    op.execute("DROP TRIGGER IF EXISTS trg_buyer_demands_updated_at ON buyer_demands;")
    op.drop_index("ix_buyer_demands_org_active", table_name="buyer_demands")
    op.drop_index("ix_buyer_demands_org_id", table_name="buyer_demands")
    op.drop_table("buyer_demands")
