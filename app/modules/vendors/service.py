from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.client_context import ClientContext
from app.core.exceptions import NotFoundError
from app.modules.master_data.models import Village
from app.modules.platform.models import PaymentMode
from app.modules.users.models import User
from app.modules.vendors.models import Vendor
from app.modules.vendors.schemas import VendorCreateRequest, VendorUpdateRequest
from app.shared.services.audit import write_activity_feed, write_audit_log


def buys_match_values(buys: str) -> tuple[str, ...]:
    """Values that satisfy a directory filter.

    ``husk`` and ``brokered_rice`` also match vendors who do both.
    ``both`` matches only vendors recorded as both.
    """
    if buys == "husk":
        return ("husk", "both")
    if buys == "brokered_rice":
        return ("brokered_rice", "both")
    if buys == "both":
        return ("both",)
    raise ValueError("buys must be husk, brokered_rice, or both")


def _ilike_term(value: str) -> str:
    escaped = value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _soft_delete(entity: Vendor, actor_user_id: UUID) -> None:
    entity.deleted_at = datetime.now(UTC)
    entity.updated_by = actor_user_id


def _audit(
    db: Session,
    *,
    org_id: UUID,
    actor_user_id: UUID,
    action: str,
    entity_id: UUID,
    before: dict | None = None,
    after: dict | None = None,
    client: ClientContext | None = None,
    summary: str | None = None,
) -> None:
    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type="vendor",
        entity_id=entity_id,
        before_state=before,
        after_state=after,
        device_id=client.device_id if client else None,
        client_type=client.client_type if client else None,
        request_id=client.request_id if client else None,
    )
    if summary:
        write_activity_feed(
            db,
            org_id=org_id,
            actor_user_id=actor_user_id,
            summary=summary,
            entity_type="vendor",
            entity_id=entity_id,
            device_id=client.device_id if client else None,
            client_type=client.client_type if client else None,
        )


def _paginate(query, page: int, page_size: int) -> tuple[list[Vendor], int]:
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def _active_vendor(db: Session, org_id: UUID, row_id: UUID) -> Vendor:
    row = (
        db.query(Vendor)
        .filter(Vendor.id == row_id, Vendor.org_id == org_id, Vendor.deleted_at.is_(None))
        .first()
    )
    if row is None:
        raise NotFoundError("Vendor not found")
    return row


def _validate_payment_mode(db: Session, org_id: UUID, payment_mode_id: UUID) -> None:
    row = (
        db.query(PaymentMode.id)
        .filter(
            PaymentMode.id == payment_mode_id,
            PaymentMode.org_id == org_id,
            PaymentMode.deleted_at.is_(None),
            PaymentMode.is_active.is_(True),
        )
        .first()
    )
    if row is None:
        raise NotFoundError("Payment mode not found")


def _validate_village(db: Session, org_id: UUID, village_id: UUID) -> None:
    row = (
        db.query(Village.id)
        .filter(Village.id == village_id, Village.org_id == org_id, Village.deleted_at.is_(None))
        .first()
    )
    if row is None:
        raise NotFoundError("Village not found")


def _validate_refs(db: Session, org_id: UUID, data: dict) -> None:
    payment_mode_id = data.get("payment_mode_id")
    if payment_mode_id is not None:
        _validate_payment_mode(db, org_id, payment_mode_id)
    village_id = data.get("village_id")
    if village_id is not None:
        _validate_village(db, org_id, village_id)


def list_vendors(
    db: Session,
    org_id: UUID,
    *,
    page: int,
    page_size: int,
    q: str | None = None,
    buys: str | None = None,
    reliability: str | None = None,
    payment_mode_id: UUID | None = None,
    objective: str | None = None,
    requirements: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Vendor], int]:
    query = db.query(Vendor).filter(Vendor.org_id == org_id, Vendor.deleted_at.is_(None))
    if buys:
        query = query.filter(Vendor.buys.in_(buys_match_values(buys)))
    if reliability:
        query = query.filter(Vendor.reliability == reliability)
    if payment_mode_id is not None:
        query = query.filter(Vendor.payment_mode_id == payment_mode_id)
    if is_active is not None:
        query = query.filter(Vendor.is_active.is_(is_active))
    if objective and objective.strip():
        term = _ilike_term(objective)
        query = query.filter(
            or_(
                Vendor.objective.ilike(term, escape="\\"),
                Vendor.objective_te.ilike(term, escape="\\"),
            )
        )
    if requirements and requirements.strip():
        term = _ilike_term(requirements)
        query = query.filter(
            or_(
                Vendor.requirements.ilike(term, escape="\\"),
                Vendor.requirements_te.ilike(term, escape="\\"),
            )
        )
    if q and q.strip():
        term = _ilike_term(q)
        query = query.filter(
            or_(
                Vendor.name.ilike(term, escape="\\"),
                Vendor.name_te.ilike(term, escape="\\"),
                Vendor.phone.ilike(term, escape="\\"),
                Vendor.alternate_phone.ilike(term, escape="\\"),
                Vendor.email.ilike(term, escape="\\"),
                Vendor.contact_person.ilike(term, escape="\\"),
                Vendor.address.ilike(term, escape="\\"),
                Vendor.objective.ilike(term, escape="\\"),
                Vendor.objective_te.ilike(term, escape="\\"),
                Vendor.requirements.ilike(term, escape="\\"),
                Vendor.requirements_te.ilike(term, escape="\\"),
            )
        )
    query = query.order_by(Vendor.name)
    return _paginate(query, page, page_size)


def label_maps(
    db: Session, rows: list[Vendor]
) -> tuple[dict[UUID, PaymentMode], dict[UUID, str], dict[UUID, str]]:
    mode_ids = {row.payment_mode_id for row in rows if row.payment_mode_id}
    village_ids = {row.village_id for row in rows if row.village_id}
    user_ids = {uid for row in rows for uid in (row.created_by, row.updated_by) if uid}
    modes: dict[UUID, PaymentMode] = {}
    if mode_ids:
        for mode in db.query(PaymentMode).filter(PaymentMode.id.in_(mode_ids)).all():
            modes[mode.id] = mode
    villages: dict[UUID, str] = {}
    if village_ids:
        for village_id, name in db.query(Village.id, Village.name).filter(Village.id.in_(village_ids)).all():
            villages[village_id] = name
    users: dict[UUID, str] = {}
    if user_ids:
        for user_id, name in db.query(User.id, User.full_name).filter(User.id.in_(user_ids)).all():
            users[user_id] = name
    return modes, villages, users


def create_vendor(
    db: Session,
    org_id: UUID,
    payload: VendorCreateRequest,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> Vendor:
    data = payload.model_dump()
    _validate_refs(db, org_id, data)
    row = Vendor(org_id=org_id, created_by=actor_user_id, updated_by=actor_user_id, **data)
    db.add(row)
    db.flush()
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="CREATE",
        entity_id=row.id,
        after=payload.model_dump(mode="json"),
        client=client,
        summary=f"Vendor created: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return row


def update_vendor(
    db: Session,
    org_id: UUID,
    row_id: UUID,
    payload: VendorUpdateRequest,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> Vendor:
    row = _active_vendor(db, org_id, row_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_refs(db, org_id, data)
    before = {"name": row.name, "buys": row.buys, "reliability": row.reliability}
    for field, value in data.items():
        setattr(row, field, value)
    row.updated_by = actor_user_id
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="UPDATE",
        entity_id=row.id,
        before=before,
        after=payload.model_dump(exclude_unset=True, mode="json"),
        client=client,
        summary=f"Vendor updated: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return row


def delete_vendor(
    db: Session, org_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    row = _active_vendor(db, org_id, row_id)
    _soft_delete(row, actor_user_id)
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="DELETE",
        entity_id=row.id,
        client=client,
        summary=f"Vendor deleted: {row.name}",
    )
    db.commit()
