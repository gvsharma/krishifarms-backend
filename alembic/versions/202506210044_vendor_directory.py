"""Vendor directory: husk buyers and rice brokers, plus RBAC."""

from typing import Sequence, Union
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migration_utils import apply_updated_at_trigger, audit_columns, org_fk

revision: str = "202506210044"
down_revision: Union[str, None] = "202506210043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

VENDOR_PERMISSIONS = [
    ("vendors:read", "View husk buyers and rice brokers", "vendors"),
    ("vendors:create", "Create husk buyers and rice brokers", "vendors"),
    ("vendors:update", "Update husk buyers and rice brokers", "vendors"),
    ("vendors:delete", "Delete husk buyers and rice brokers", "vendors"),
]

VENDOR_ROLE_GRANTS = {
    "OWNER": [code for code, _, _ in VENDOR_PERMISSIONS],
    "MANAGER": ["vendors:read", "vendors:create", "vendors:update"],
    "SUPERVISOR": ["vendors:read"],
}


def _grant_permissions(conn, org_id: str) -> None:
    for role_code, perm_codes in VENDOR_ROLE_GRANTS.items():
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
        "vendors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=15), nullable=True),
        sa.Column("alternate_phone", sa.String(length=15), nullable=True),
        sa.Column("email", sa.String(length=200), nullable=True),
        sa.Column("contact_person", sa.String(length=200), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gstin", sa.String(length=20), nullable=True),
        sa.Column("buys", sa.String(length=20), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("objective_te", sa.Text(), nullable=True),
        sa.Column("reliability", sa.String(length=20), server_default=sa.text("'unknown'"), nullable=False),
        sa.Column("payment_mode_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("typical_rate_inr", sa.Numeric(14, 2), nullable=True),
        sa.Column("requirements", sa.Text(), nullable=False),
        sa.Column("requirements_te", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["village_id"], ["villages.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_mode_id"], ["payment_modes.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "buys IN ('husk', 'brokered_rice', 'both')",
            name="ck_vendors_buys",
        ),
        sa.CheckConstraint(
            "reliability IN ('high', 'medium', 'low', 'unknown')",
            name="ck_vendors_reliability",
        ),
        sa.CheckConstraint(
            "typical_rate_inr IS NULL OR typical_rate_inr >= 0",
            name="ck_vendors_typical_rate_non_negative",
        ),
    )
    op.create_index("ix_vendors_org_id", "vendors", ["org_id"])
    op.create_index(
        "ix_vendors_org_buys_active",
        "vendors",
        ["org_id", "buys"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_vendors_org_reliability_active",
        "vendors",
        ["org_id", "reliability"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_vendors_org_payment_mode_active",
        "vendors",
        ["org_id", "payment_mode_id"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    apply_updated_at_trigger("vendors")

    conn = op.get_bind()
    for code, description, module in VENDOR_PERMISSIONS:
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
    codes = [code for code, _, _ in VENDOR_PERMISSIONS]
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

    op.execute("DROP TRIGGER IF EXISTS trg_vendors_updated_at ON vendors;")
    op.drop_index("ix_vendors_org_payment_mode_active", table_name="vendors")
    op.drop_index("ix_vendors_org_reliability_active", table_name="vendors")
    op.drop_index("ix_vendors_org_buys_active", table_name="vendors")
    op.drop_index("ix_vendors_org_id", table_name="vendors")
    op.drop_table("vendors")
