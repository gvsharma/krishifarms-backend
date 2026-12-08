from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.core.client_context import ClientContext
from app.core.exceptions import AppError, NotFoundError
from app.modules.buyer_demands.models import COMMODITIES, BuyerDemand, BuyerDemandCommodity
from app.modules.buyer_demands.schemas import BuyerDemandCreateRequest, BuyerDemandUpdateRequest
from app.modules.master_data.models import Village
from app.modules.users.models import User
from app.shared.services.audit import write_activity_feed, write_audit_log


def corn_condition_match_values(condition: str) -> tuple[str, ...]:
    """Values that satisfy a corn moisture filter.

    ``wet`` and ``dry`` also match seekers who take both.
    ``both`` matches only seekers recorded as both.
    """
    if condition == "wet":
        return ("wet", "both")
    if condition == "dry":
        return ("dry", "both")
    if condition == "both":
        return ("both",)
    raise ValueError("corn_condition must be wet, dry, or both")


def _ilike_term(value: str) -> str:
    escaped = value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _soft_delete(entity: BuyerDemand | BuyerDemandCommodity, actor_user_id: UUID) -> None:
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
        entity_type="buyer_demand",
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
            entity_type="buyer_demand",
            entity_id=entity_id,
            device_id=client.device_id if client else None,
            client_type=client.client_type if client else None,
        )


def _paginate(query, page: int, page_size: int) -> tuple[list[BuyerDemand], int]:
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def _base_query(db: Session, org_id: UUID):
    return (
        db.query(BuyerDemand)
        .options(selectinload(BuyerDemand.commodities))
        .filter(BuyerDemand.org_id == org_id, BuyerDemand.deleted_at.is_(None))
    )


def _active_demand(db: Session, org_id: UUID, row_id: UUID) -> BuyerDemand:
    row = _base_query(db, org_id).filter(BuyerDemand.id == row_id).first()
    if row is None:
        raise NotFoundError("Buyer demand not found")
    return row


def _validate_village(db: Session, org_id: UUID, village_id: UUID | None) -> None:
    if village_id is None:
        return
    row = (
        db.query(Village.id)
        .filter(Village.id == village_id, Village.org_id == org_id, Village.deleted_at.is_(None))
        .first()
    )
    if row is None:
        raise NotFoundError("Village not found")


def _apply_lines(
    row: BuyerDemand, lines: list[dict], actor_user_id: UUID
) -> None:
    active = {line.commodity: line for line in row.commodities if line.deleted_at is None}
    incoming = {line["commodity"] for line in lines}
    for payload in lines:
        current = active.get(payload["commodity"])
        if current is None:
            row.commodities.append(
                BuyerDemandCommodity(
                    org_id=row.org_id,
                    created_by=actor_user_id,
                    updated_by=actor_user_id,
                    **payload,
                )
            )
            continue
        for field, value in payload.items():
            setattr(current, field, value)
        current.updated_by = actor_user_id
    for commodity, current in active.items():
        if commodity not in incoming:
            _soft_delete(current, actor_user_id)


def list_buyer_demands(
    db: Session,
    org_id: UUID,
    *,
    page: int,
    page_size: int,
    q: str | None = None,
    commodity: str | None = None,
    corn_condition: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[BuyerDemand], int]:
    if corn_condition and commodity != "corn":
        raise AppError("corn_condition applies only when commodity is corn")
    if commodity and commodity not in COMMODITIES:
        raise AppError("Unknown commodity")

    query = _base_query(db, org_id)
    if is_active is not None:
        query = query.filter(BuyerDemand.is_active.is_(is_active))
    if commodity:
        line_filters = [
            BuyerDemandCommodity.buyer_demand_id == BuyerDemand.id,
            BuyerDemandCommodity.org_id == org_id,
            BuyerDemandCommodity.deleted_at.is_(None),
            BuyerDemandCommodity.commodity == commodity,
        ]
        if corn_condition:
            line_filters.append(
                BuyerDemandCommodity.corn_condition.in_(corn_condition_match_values(corn_condition))
            )
        query = query.filter(db.query(BuyerDemandCommodity.id).filter(*line_filters).exists())
    if q and q.strip():
        term = _ilike_term(q)
        requirement_match = (
            db.query(BuyerDemandCommodity.id)
            .filter(
                BuyerDemandCommodity.buyer_demand_id == BuyerDemand.id,
                BuyerDemandCommodity.deleted_at.is_(None),
                or_(
                    BuyerDemandCommodity.requirement.ilike(term, escape="\\"),
                    BuyerDemandCommodity.requirement_te.ilike(term, escape="\\"),
                ),
            )
            .exists()
        )
        query = query.filter(
            or_(
                BuyerDemand.name.ilike(term, escape="\\"),
                BuyerDemand.name_te.ilike(term, escape="\\"),
                BuyerDemand.phone.ilike(term, escape="\\"),
                BuyerDemand.contact_person.ilike(term, escape="\\"),
                BuyerDemand.address.ilike(term, escape="\\"),
                BuyerDemand.gstin.ilike(term, escape="\\"),
                BuyerDemand.notes.ilike(term, escape="\\"),
                requirement_match,
            )
        )
    query = query.order_by(BuyerDemand.name)
    return _paginate(query, page, page_size)


def label_maps(db: Session, rows: list[BuyerDemand]) -> tuple[dict[UUID, str], dict[UUID, str]]:
    village_ids = {row.village_id for row in rows if row.village_id}
    user_ids = {uid for row in rows for uid in (row.created_by, row.updated_by) if uid}
    villages: dict[UUID, str] = {}
    if village_ids:
        for village_id, name in db.query(Village.id, Village.name).filter(Village.id.in_(village_ids)).all():
            villages[village_id] = name
    users: dict[UUID, str] = {}
    if user_ids:
        for user_id, name in db.query(User.id, User.full_name).filter(User.id.in_(user_ids)).all():
            users[user_id] = name
    return villages, users


def create_buyer_demand(
    db: Session,
    org_id: UUID,
    payload: BuyerDemandCreateRequest,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> BuyerDemand:
    data = payload.model_dump()
    lines = data.pop("commodities")
    _validate_village(db, org_id, data.get("village_id"))
    row = BuyerDemand(org_id=org_id, created_by=actor_user_id, updated_by=actor_user_id, **data)
    db.add(row)
    db.flush()
    _apply_lines(row, lines, actor_user_id)
    db.flush()
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="CREATE",
        entity_id=row.id,
        after=payload.model_dump(mode="json"),
        client=client,
        summary=f"Buyer demand created: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return row


def update_buyer_demand(
    db: Session,
    org_id: UUID,
    row_id: UUID,
    payload: BuyerDemandUpdateRequest,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> BuyerDemand:
    row = _active_demand(db, org_id, row_id)
    data = payload.model_dump(exclude_unset=True)
    lines = data.pop("commodities", None)
    if "village_id" in data:
        _validate_village(db, org_id, data.get("village_id"))
    before = {"name": row.name}
    for field, value in data.items():
        setattr(row, field, value)
    if lines is not None:
        _apply_lines(row, lines, actor_user_id)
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
        summary=f"Buyer demand updated: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return row


def delete_buyer_demand(
    db: Session, org_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    row = _active_demand(db, org_id, row_id)
    _soft_delete(row, actor_user_id)
    for line in row.commodities:
        if line.deleted_at is None:
            _soft_delete(line, actor_user_id)
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="DELETE",
        entity_id=row.id,
        client=client,
        summary=f"Buyer demand deleted: {row.name}",
    )
    db.commit()
