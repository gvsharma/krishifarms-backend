"""Rice miller finder: millers, paddy, moisture, deductions, payments, RBAC."""

from typing import Sequence, Union
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migration_utils import apply_updated_at_trigger, audit_columns, org_fk

revision: str = "202506210045"
down_revision: Union[str, None] = "202506210044"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERMISSIONS = [
    ("rice_millers:read", "View and search rice millers", "rice_millers"),
    ("rice_millers:create", "Create rice millers", "rice_millers"),
    ("rice_millers:update", "Update rice millers and their terms", "rice_millers"),
    ("rice_millers:delete", "Soft-delete rice millers", "rice_millers"),
]

ROLE_GRANTS = {
    "OWNER": [p[0] for p in PERMISSIONS],
    "MANAGER": ["rice_millers:read", "rice_millers:create", "rice_millers:update"],
    "SUPERVISOR": ["rice_millers:read"],
}

_PAYMENT_TERMS = "('one_week','10_days','2_weeks','20_days','custom')"
_CREDIBILITY = "('unrated','low','fair','good','excellent')"
_KINDS = "('moisture','bag_weight','quality','impurity','other')"
_BASES = "('per_quintal','percent','per_bag','flat')"


def _grant_permissions(conn, org_id: str) -> None:
    for role_code, perm_codes in ROLE_GRANTS.items():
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
        "rice_millers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=15), nullable=True),
        sa.Column("alternate_phone", sa.String(length=15), nullable=True),
        sa.Column("contact_person", sa.String(length=200), nullable=True),
        sa.Column("contact_person_te", sa.Text(), nullable=True),
        sa.Column("email", sa.String(length=200), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("address_te", sa.Text(), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gstin", sa.String(length=15), nullable=True),
        sa.Column("payment_terms", sa.String(length=20), nullable=True),
        sa.Column("payment_terms_custom", sa.Text(), nullable=True),
        sa.Column("payment_notes", sa.Text(), nullable=True),
        sa.Column("payment_notes_te", sa.Text(), nullable=True),
        sa.Column("credibility_rating", sa.String(length=20), server_default="unrated", nullable=False),
        sa.Column("credibility_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("credibility_notes", sa.Text(), nullable=True),
        sa.Column("credibility_notes_te", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("notes_te", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["village_id"], ["villages.id"], ondelete="SET NULL"),
        sa.CheckConstraint(
            f"credibility_rating IN {_CREDIBILITY}",
            name="ck_rm_millers_credibility_rating",
        ),
        sa.CheckConstraint(
            "credibility_score IS NULL OR (credibility_score >= 0 AND credibility_score <= 100)",
            name="ck_rm_millers_credibility_score",
        ),
        sa.CheckConstraint(
            f"payment_terms IS NULL OR payment_terms IN {_PAYMENT_TERMS}",
            name="ck_rm_millers_payment_terms",
        ),
    )
    op.create_index("ix_rice_millers_org_id", "rice_millers", ["org_id"])
    op.create_index("ix_rice_millers_org_name", "rice_millers", ["org_id", "name"])

    op.create_table(
        "rice_miller_paddy_acceptances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("miller_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("crop_type_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("variety_name", sa.String(length=120), nullable=True),
        sa.Column("variety_name_te", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["miller_id"], ["rice_millers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["crop_type_id"], ["crop_types.id"], ondelete="SET NULL"),
        sa.CheckConstraint(
            "crop_type_id IS NOT NULL OR (variety_name IS NOT NULL AND btrim(variety_name) <> '')",
            name="ck_rm_paddy_variety",
        ),
    )
    op.create_index("ix_rm_paddy_miller", "rice_miller_paddy_acceptances", ["miller_id"])
    op.create_index("ix_rm_paddy_org", "rice_miller_paddy_acceptances", ["org_id"])

    op.create_table(
        "rice_miller_moisture_bands",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("miller_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("min_moisture_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("max_moisture_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("notes_te", sa.Text(), nullable=True),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["miller_id"], ["rice_millers.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "min_moisture_pct >= 0 AND max_moisture_pct <= 100 AND min_moisture_pct <= max_moisture_pct",
            name="ck_rm_moisture_range",
        ),
    )
    op.create_index("ix_rm_moisture_miller", "rice_miller_moisture_bands", ["miller_id"])

    op.create_table(
        "rice_miller_deduction_patterns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("miller_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("basis", sa.String(length=20), nullable=False),
        sa.Column("amount_inr", sa.Numeric(14, 2), nullable=True),
        sa.Column("rate_percent", sa.Numeric(5, 2), nullable=True),
        sa.Column("threshold_moisture_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("per_bag_kg", sa.Numeric(8, 3), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("notes_te", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["miller_id"], ["rice_millers.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(f"kind IN {_KINDS}", name="ck_rm_deduction_kind"),
        sa.CheckConstraint(f"basis IN {_BASES}", name="ck_rm_deduction_basis"),
        sa.CheckConstraint(
            """
            (
              basis = 'percent'
              AND rate_percent IS NOT NULL
              AND amount_inr IS NULL
            ) OR (
              basis IN ('per_quintal', 'per_bag', 'flat')
              AND amount_inr IS NOT NULL
              AND rate_percent IS NULL
            )
            """,
            name="ck_rm_deduction_amounts",
        ),
        sa.CheckConstraint(
            "amount_inr IS NULL OR amount_inr >= 0",
            name="ck_rm_deduction_amount_non_neg",
        ),
        sa.CheckConstraint(
            "rate_percent IS NULL OR (rate_percent >= 0 AND rate_percent <= 100)",
            name="ck_rm_deduction_percent",
        ),
        sa.CheckConstraint(
            "threshold_moisture_pct IS NULL OR (threshold_moisture_pct >= 0 AND threshold_moisture_pct <= 100)",
            name="ck_rm_deduction_threshold",
        ),
        sa.CheckConstraint(
            "per_bag_kg IS NULL OR per_bag_kg >= 0",
            name="ck_rm_deduction_per_bag",
        ),
    )
    op.create_index("ix_rm_deduction_miller", "rice_miller_deduction_patterns", ["miller_id"])

    op.create_table(
        "rice_miller_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("miller_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_mode_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reference_no", sa.String(length=100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("notes_te", sa.Text(), nullable=True),
        *audit_columns(),
        org_fk(),
        sa.ForeignKeyConstraint(["miller_id"], ["rice_millers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_mode_id"], ["payment_modes.id"], ondelete="SET NULL"),
        sa.CheckConstraint("direction IN ('received','paid')", name="ck_rm_payments_direction"),
        sa.CheckConstraint("amount > 0", name="ck_rm_payments_amount"),
    )
    op.create_index("ix_rm_payments_miller", "rice_miller_payments", ["miller_id"])
    op.create_index("ix_rm_payments_paid_on", "rice_miller_payments", ["org_id", "paid_on"])

    for table in (
        "rice_millers",
        "rice_miller_paddy_acceptances",
        "rice_miller_moisture_bands",
        "rice_miller_deduction_patterns",
        "rice_miller_payments",
    ):
        apply_updated_at_trigger(table)

    conn = op.get_bind()
    for code, description, module in PERMISSIONS:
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
    codes = [p[0] for p in PERMISSIONS]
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

    for table in (
        "rice_miller_payments",
        "rice_miller_deduction_patterns",
        "rice_miller_moisture_bands",
        "rice_miller_paddy_acceptances",
        "rice_millers",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table};")
    op.drop_index("ix_rm_payments_paid_on", table_name="rice_miller_payments")
    op.drop_index("ix_rm_payments_miller", table_name="rice_miller_payments")
    op.drop_table("rice_miller_payments")
    op.drop_index("ix_rm_deduction_miller", table_name="rice_miller_deduction_patterns")
    op.drop_table("rice_miller_deduction_patterns")
    op.drop_index("ix_rm_moisture_miller", table_name="rice_miller_moisture_bands")
    op.drop_table("rice_miller_moisture_bands")
    op.drop_index("ix_rm_paddy_org", table_name="rice_miller_paddy_acceptances")
    op.drop_index("ix_rm_paddy_miller", table_name="rice_miller_paddy_acceptances")
    op.drop_table("rice_miller_paddy_acceptances")
    op.drop_index("ix_rice_millers_org_name", table_name="rice_millers")
    op.drop_index("ix_rice_millers_org_id", table_name="rice_millers")
    op.drop_table("rice_millers")
