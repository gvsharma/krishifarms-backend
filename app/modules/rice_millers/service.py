"""Org-scoped rice miller finder: capture terms and search who can take paddy."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, exists, or_
from sqlalchemy.orm import Session

from app.core.client_context import ClientContext
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.master_data.models import CropType, Village
from app.modules.platform.models import PaymentMode
from app.modules.rice_millers.models import (
    RiceMiller,
    RiceMillerDeductionPattern,
    RiceMillerMoistureBand,
    RiceMillerPaddyAcceptance,
    RiceMillerPayment,
)
from app.modules.rice_millers.schemas import (
    DeductionPatternResponse,
    DeductionPatternUpdate,
    DeductionPatternWrite,
    MoistureBandResponse,
    MoistureBandUpdate,
    MoistureBandWrite,
    PaddyAcceptanceResponse,
    PaddyAcceptanceUpdate,
    PaddyAcceptanceWrite,
    PaymentResponse,
    PaymentUpdate,
    PaymentWrite,
    RiceMillerDetail,
    RiceMillerSummary,
    RiceMillerUpdate,
    RiceMillerWrite,
    assert_custom_terms,
    assert_deduction_amounts,
    assert_moisture_order,
)
from app.modules.users.models import User
from app.shared.services.audit import write_activity_feed, write_audit_log

_ZERO = Decimal("0.00")
_NESTED = {"paddy_types", "moisture_bands", "deduction_patterns", "payments"}


def payment_totals(payments: list) -> tuple[Decimal, Decimal]:
    """Sum received and paid amounts. Inputs and outputs stay Decimal."""
    received = _ZERO
    paid = _ZERO
    for row in payments:
        amount = row.amount if isinstance(row.amount, Decimal) else Decimal(str(row.amount))
        if row.direction == "received":
            received += amount
        elif row.direction == "paid":
            paid += amount
    return received.quantize(Decimal("0.01")), paid.quantize(Decimal("0.01"))


def list_rice_millers(
    db: Session,
    org_id: UUID,
    *,
    page: int,
    page_size: int,
    q: str | None = None,
    paddy_type: str | None = None,
    crop_type_id: UUID | None = None,
    moisture_pct: Decimal | None = None,
    min_credibility_score: Decimal | None = None,
    credibility_rating: str | None = None,
    payment_terms: str | None = None,
    village_id: UUID | None = None,
    is_active: bool | None = None,
    sort: str = "name",
) -> tuple[list[RiceMillerSummary], int]:
    query = db.query(RiceMiller).filter(RiceMiller.org_id == org_id, RiceMiller.deleted_at.is_(None))
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                RiceMiller.name.ilike(like),
                RiceMiller.name_te.ilike(like),
                RiceMiller.phone.ilike(like),
                RiceMiller.alternate_phone.ilike(like),
                RiceMiller.contact_person.ilike(like),
                RiceMiller.contact_person_te.ilike(like),
            )
        )
    if crop_type_id is not None or (paddy_type and paddy_type.strip()):
        query = query.filter(
            _paddy_exists(org_id, crop_type_id=crop_type_id, paddy_type=paddy_type)
        )
    if moisture_pct is not None:
        query = query.filter(_moisture_exists(org_id, moisture_pct))
    if min_credibility_score is not None:
        query = query.filter(RiceMiller.credibility_score >= min_credibility_score)
    if credibility_rating:
        query = query.filter(RiceMiller.credibility_rating == credibility_rating)
    if payment_terms:
        query = query.filter(RiceMiller.payment_terms == payment_terms)
    if village_id is not None:
        query = query.filter(RiceMiller.village_id == village_id)
    if is_active is not None:
        query = query.filter(RiceMiller.is_active.is_(is_active))
    query = _apply_sort(query, sort)
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return _summaries(db, org_id, rows), total


def get_rice_miller(db: Session, org_id: UUID, miller_id: UUID) -> RiceMillerDetail:
    row = _get_miller(db, org_id, miller_id)
    return _details(db, org_id, [row])[0]


def create_rice_miller(
    db: Session,
    org_id: UUID,
    payload: RiceMillerWrite,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> RiceMillerDetail:
    _require_village(db, org_id, payload.village_id)
    data = payload.model_dump(exclude=_NESTED)
    row = RiceMiller(org_id=org_id, created_by=actor_user_id, updated_by=actor_user_id, **data)
    db.add(row)
    db.flush()
    for item in payload.paddy_types:
        _insert_paddy(db, org_id, row.id, item, actor_user_id)
    for item in payload.moisture_bands:
        _insert_moisture(db, org_id, row.id, item, actor_user_id)
    for item in payload.deduction_patterns:
        _insert_deduction(db, org_id, row.id, item, actor_user_id)
    for item in payload.payments:
        _insert_payment(db, org_id, row.id, item, actor_user_id)
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="CREATE",
        entity_type="rice_miller",
        entity_id=row.id,
        after=payload.model_dump(mode="json"),
        client=client,
        summary=f"Rice miller created: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return _details(db, org_id, [row])[0]


def update_rice_miller(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    payload: RiceMillerUpdate,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> RiceMillerDetail:
    row = _get_miller(db, org_id, miller_id)
    data = payload.model_dump(exclude_unset=True)
    if "village_id" in data:
        _require_village(db, org_id, data["village_id"])
    before = {"name": row.name, "payment_terms": row.payment_terms}
    for field, value in data.items():
        setattr(row, field, value)
    try:
        assert_custom_terms(row.payment_terms, row.payment_terms_custom)
    except ValueError as exc:
        raise ConflictError(str(exc)) from exc
    row.updated_by = actor_user_id
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="UPDATE",
        entity_type="rice_miller",
        entity_id=row.id,
        before=before,
        after=payload.model_dump(exclude_unset=True, mode="json"),
        client=client,
        summary=f"Rice miller updated: {row.name}",
    )
    db.commit()
    db.refresh(row)
    return _details(db, org_id, [row])[0]


def delete_rice_miller(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> None:
    row = _get_miller(db, org_id, miller_id)
    _soft_delete(row, actor_user_id)
    for model in (
        RiceMillerPaddyAcceptance,
        RiceMillerMoistureBand,
        RiceMillerDeductionPattern,
        RiceMillerPayment,
    ):
        children = (
            db.query(model)
            .filter(model.org_id == org_id, model.miller_id == row.id, model.deleted_at.is_(None))
            .all()
        )
        for child in children:
            _soft_delete(child, actor_user_id)
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="DELETE",
        entity_type="rice_miller",
        entity_id=row.id,
        client=client,
        summary=f"Rice miller deleted: {row.name}",
    )
    db.commit()


def list_paddy(db: Session, org_id: UUID, miller_id: UUID) -> list[PaddyAcceptanceResponse]:
    _get_miller(db, org_id, miller_id)
    detail = get_rice_miller(db, org_id, miller_id)
    return detail.paddy_types


def create_paddy(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    payload: PaddyAcceptanceWrite,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> PaddyAcceptanceResponse:
    _get_miller(db, org_id, miller_id)
    row = _insert_paddy(db, org_id, miller_id, payload, actor_user_id)
    _audit_child(db, org_id, actor_user_id, client, "CREATE", "rice_miller_paddy", row.id, payload, "Paddy type added")
    db.commit()
    db.refresh(row)
    return _paddy_responses(db, org_id, [row])[0]


def update_paddy(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    row_id: UUID,
    payload: PaddyAcceptanceUpdate,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> PaddyAcceptanceResponse:
    row = _get_child(db, RiceMillerPaddyAcceptance, org_id, miller_id, row_id, "Paddy type")
    data = payload.model_dump(exclude_unset=True)
    if "crop_type_id" in data:
        _require_crop(db, org_id, data["crop_type_id"])
    for field, value in data.items():
        setattr(row, field, value)
    if row.crop_type_id is None and not (row.variety_name or "").strip():
        raise ConflictError("Provide crop_type_id or variety_name")
    row.updated_by = actor_user_id
    _audit_child(db, org_id, actor_user_id, client, "UPDATE", "rice_miller_paddy", row.id, payload, "Paddy type updated")
    db.commit()
    db.refresh(row)
    return _paddy_responses(db, org_id, [row])[0]


def delete_paddy(
    db: Session, org_id: UUID, miller_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    _delete_child(
        db, RiceMillerPaddyAcceptance, org_id, miller_id, row_id, actor_user_id, client, "rice_miller_paddy", "Paddy type"
    )


def list_moisture(db: Session, org_id: UUID, miller_id: UUID) -> list[MoistureBandResponse]:
    _get_miller(db, org_id, miller_id)
    return get_rice_miller(db, org_id, miller_id).moisture_bands


def create_moisture(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    payload: MoistureBandWrite,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> MoistureBandResponse:
    _get_miller(db, org_id, miller_id)
    row = _insert_moisture(db, org_id, miller_id, payload, actor_user_id)
    _audit_child(
        db, org_id, actor_user_id, client, "CREATE", "rice_miller_moisture", row.id, payload, "Moisture band added"
    )
    db.commit()
    db.refresh(row)
    return MoistureBandResponse.model_validate(row)


def update_moisture(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    row_id: UUID,
    payload: MoistureBandUpdate,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> MoistureBandResponse:
    row = _get_child(db, RiceMillerMoistureBand, org_id, miller_id, row_id, "Moisture band")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    try:
        assert_moisture_order(row.min_moisture_pct, row.max_moisture_pct)
    except ValueError as exc:
        raise ConflictError(str(exc)) from exc
    row.updated_by = actor_user_id
    _audit_child(
        db, org_id, actor_user_id, client, "UPDATE", "rice_miller_moisture", row.id, payload, "Moisture band updated"
    )
    db.commit()
    db.refresh(row)
    return MoistureBandResponse.model_validate(row)


def delete_moisture(
    db: Session, org_id: UUID, miller_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    _delete_child(
        db,
        RiceMillerMoistureBand,
        org_id,
        miller_id,
        row_id,
        actor_user_id,
        client,
        "rice_miller_moisture",
        "Moisture band",
    )


def list_deductions(db: Session, org_id: UUID, miller_id: UUID) -> list[DeductionPatternResponse]:
    _get_miller(db, org_id, miller_id)
    return get_rice_miller(db, org_id, miller_id).deduction_patterns


def create_deduction(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    payload: DeductionPatternWrite,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> DeductionPatternResponse:
    _get_miller(db, org_id, miller_id)
    row = _insert_deduction(db, org_id, miller_id, payload, actor_user_id)
    _audit_child(
        db, org_id, actor_user_id, client, "CREATE", "rice_miller_deduction", row.id, payload, "Deduction pattern added"
    )
    db.commit()
    db.refresh(row)
    return DeductionPatternResponse.model_validate(row)


def update_deduction(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    row_id: UUID,
    payload: DeductionPatternUpdate,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> DeductionPatternResponse:
    row = _get_child(db, RiceMillerDeductionPattern, org_id, miller_id, row_id, "Deduction pattern")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    try:
        assert_deduction_amounts(row.basis, row.amount_inr, row.rate_percent)
    except ValueError as exc:
        raise ConflictError(str(exc)) from exc
    row.updated_by = actor_user_id
    _audit_child(
        db,
        org_id,
        actor_user_id,
        client,
        "UPDATE",
        "rice_miller_deduction",
        row.id,
        payload,
        "Deduction pattern updated",
    )
    db.commit()
    db.refresh(row)
    return DeductionPatternResponse.model_validate(row)


def delete_deduction(
    db: Session, org_id: UUID, miller_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    _delete_child(
        db,
        RiceMillerDeductionPattern,
        org_id,
        miller_id,
        row_id,
        actor_user_id,
        client,
        "rice_miller_deduction",
        "Deduction pattern",
    )


def list_payments(db: Session, org_id: UUID, miller_id: UUID) -> tuple[list[PaymentResponse], Decimal, Decimal]:
    detail = get_rice_miller(db, org_id, miller_id)
    return detail.payments, detail.payments_received_inr, detail.payments_paid_inr


def create_payment(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    payload: PaymentWrite,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> PaymentResponse:
    _get_miller(db, org_id, miller_id)
    row = _insert_payment(db, org_id, miller_id, payload, actor_user_id)
    _audit_child(
        db, org_id, actor_user_id, client, "CREATE", "rice_miller_payment", row.id, payload, "Miller payment recorded"
    )
    db.commit()
    db.refresh(row)
    return _payment_responses(db, org_id, [row])[0]


def update_payment(
    db: Session,
    org_id: UUID,
    miller_id: UUID,
    row_id: UUID,
    payload: PaymentUpdate,
    actor_user_id: UUID,
    client: ClientContext | None,
) -> PaymentResponse:
    row = _get_child(db, RiceMillerPayment, org_id, miller_id, row_id, "Payment")
    data = payload.model_dump(exclude_unset=True)
    if "payment_mode_id" in data:
        _require_payment_mode(db, org_id, data["payment_mode_id"])
    for field, value in data.items():
        setattr(row, field, value)
    if not isinstance(row.amount, Decimal) or row.amount <= 0:
        raise ConflictError("Payment amount must be greater than zero")
    row.updated_by = actor_user_id
    _audit_child(
        db, org_id, actor_user_id, client, "UPDATE", "rice_miller_payment", row.id, payload, "Miller payment updated"
    )
    db.commit()
    db.refresh(row)
    return _payment_responses(db, org_id, [row])[0]


def delete_payment(
    db: Session, org_id: UUID, miller_id: UUID, row_id: UUID, actor_user_id: UUID, client: ClientContext | None
) -> None:
    _delete_child(
        db, RiceMillerPayment, org_id, miller_id, row_id, actor_user_id, client, "rice_miller_payment", "Payment"
    )


def _paddy_exists(org_id: UUID, *, crop_type_id: UUID | None, paddy_type: str | None):
    conds = [
        RiceMillerPaddyAcceptance.miller_id == RiceMiller.id,
        RiceMillerPaddyAcceptance.org_id == org_id,
        RiceMillerPaddyAcceptance.deleted_at.is_(None),
    ]
    if crop_type_id is not None:
        conds.append(RiceMillerPaddyAcceptance.crop_type_id == crop_type_id)
    if paddy_type and paddy_type.strip():
        like = f"%{paddy_type.strip()}%"
        conds.append(
            or_(
                RiceMillerPaddyAcceptance.variety_name.ilike(like),
                RiceMillerPaddyAcceptance.variety_name_te.ilike(like),
            )
        )
    return exists().where(and_(*conds))


def _moisture_exists(org_id: UUID, moisture_pct: Decimal):
    return exists().where(
        and_(
            RiceMillerMoistureBand.miller_id == RiceMiller.id,
            RiceMillerMoistureBand.org_id == org_id,
            RiceMillerMoistureBand.deleted_at.is_(None),
            RiceMillerMoistureBand.min_moisture_pct <= moisture_pct,
            RiceMillerMoistureBand.max_moisture_pct >= moisture_pct,
        )
    )


def _apply_sort(query, sort: str):
    if sort == "-name":
        return query.order_by(RiceMiller.name.desc())
    if sort == "credibility_score":
        return query.order_by(RiceMiller.credibility_score.asc().nulls_last(), RiceMiller.name.asc())
    if sort == "-credibility_score":
        return query.order_by(RiceMiller.credibility_score.desc().nulls_last(), RiceMiller.name.asc())
    return query.order_by(RiceMiller.name.asc())


def _summaries(db: Session, org_id: UUID, rows: list[RiceMiller]) -> list[RiceMillerSummary]:
    return [_summary_from_detail(item) for item in _details(db, org_id, rows)]


def _summary_from_detail(detail: RiceMillerDetail) -> RiceMillerSummary:
    data = detail.model_dump()
    return RiceMillerSummary.model_validate(data)


def _details(db: Session, org_id: UUID, rows: list[RiceMiller]) -> list[RiceMillerDetail]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    paddies = _grouped(db, RiceMillerPaddyAcceptance, org_id, ids)
    bands = _grouped(db, RiceMillerMoistureBand, org_id, ids)
    deductions = _grouped(db, RiceMillerDeductionPattern, org_id, ids)
    payments = _grouped(db, RiceMillerPayment, org_id, ids)
    crop_ids = {p.crop_type_id for group in paddies.values() for p in group if p.crop_type_id}
    mode_ids = {p.payment_mode_id for group in payments.values() for p in group if p.payment_mode_id}
    crops = _crop_map(db, org_id, crop_ids)
    modes = _mode_map(db, org_id, mode_ids)
    names = _user_names(db, {uid for row in rows for uid in (row.created_by, row.updated_by) if uid})
    details: list[RiceMillerDetail] = []
    for row in rows:
        miller_paddies = sorted(paddies.get(row.id, []), key=lambda p: (p.variety_name or "", str(p.id)))
        miller_bands = sorted(bands.get(row.id, []), key=lambda b: (b.min_moisture_pct, b.max_moisture_pct))
        miller_deductions = sorted(deductions.get(row.id, []), key=lambda d: d.name)
        miller_payments = sorted(payments.get(row.id, []), key=lambda p: (p.paid_on, p.created_at), reverse=True)
        received, paid = payment_totals(miller_payments)
        labels, labels_te = _paddy_labels(miller_paddies, crops)
        moisture_min = min((b.min_moisture_pct for b in miller_bands), default=None)
        moisture_max = max((b.max_moisture_pct for b in miller_bands), default=None)
        details.append(
            RiceMillerDetail(
                id=row.id,
                name=row.name,
                name_te=row.name_te,
                phone=row.phone,
                alternate_phone=row.alternate_phone,
                contact_person=row.contact_person,
                contact_person_te=row.contact_person_te,
                village_id=row.village_id,
                payment_terms=row.payment_terms,
                payment_terms_custom=row.payment_terms_custom,
                credibility_rating=row.credibility_rating,
                credibility_score=row.credibility_score,
                is_active=row.is_active,
                paddy_labels=labels,
                paddy_labels_te=labels_te,
                moisture_min_pct=moisture_min,
                moisture_max_pct=moisture_max,
                deduction_pattern_count=len(miller_deductions),
                payments_received_inr=received,
                payments_paid_inr=paid,
                email=row.email,
                address=row.address,
                address_te=row.address_te,
                gstin=row.gstin,
                payment_notes=row.payment_notes,
                payment_notes_te=row.payment_notes_te,
                credibility_notes=row.credibility_notes,
                credibility_notes_te=row.credibility_notes_te,
                notes=row.notes,
                notes_te=row.notes_te,
                paddy_types=_paddy_responses_from(miller_paddies, crops),
                moisture_bands=[MoistureBandResponse.model_validate(b) for b in miller_bands],
                deduction_patterns=[DeductionPatternResponse.model_validate(d) for d in miller_deductions],
                payments=_payment_responses_from(miller_payments, modes),
                created_by=row.created_by,
                created_by_name=names.get(row.created_by) if row.created_by else None,
                updated_by=row.updated_by,
                updated_by_name=names.get(row.updated_by) if row.updated_by else None,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
        )
    return details


def _paddy_labels(rows: list[RiceMillerPaddyAcceptance], crops: dict) -> tuple[list[str], list[str]]:
    labels: list[str] = []
    labels_te: list[str] = []
    for row in rows:
        crop = crops.get(row.crop_type_id) if row.crop_type_id else None
        label = row.variety_name or (crop.name if crop else None)
        label_te = row.variety_name_te or (crop.name_te if crop else None) or label
        if label:
            labels.append(label)
        if label_te:
            labels_te.append(label_te)
    return labels, labels_te


def _paddy_responses(db: Session, org_id: UUID, rows: list[RiceMillerPaddyAcceptance]) -> list[PaddyAcceptanceResponse]:
    crop_ids = {row.crop_type_id for row in rows if row.crop_type_id}
    return _paddy_responses_from(rows, _crop_map(db, org_id, crop_ids))


def _paddy_responses_from(rows: list[RiceMillerPaddyAcceptance], crops: dict) -> list[PaddyAcceptanceResponse]:
    items: list[PaddyAcceptanceResponse] = []
    for row in rows:
        crop = crops.get(row.crop_type_id) if row.crop_type_id else None
        data = PaddyAcceptanceResponse.model_validate(row)
        items.append(
            data.model_copy(
                update={
                    "crop_type_name": crop.name if crop else None,
                    "crop_type_name_te": crop.name_te if crop else None,
                }
            )
        )
    return items


def _payment_responses(db: Session, org_id: UUID, rows: list[RiceMillerPayment]) -> list[PaymentResponse]:
    mode_ids = {row.payment_mode_id for row in rows if row.payment_mode_id}
    return _payment_responses_from(rows, _mode_map(db, org_id, mode_ids))


def _payment_responses_from(rows: list[RiceMillerPayment], modes: dict) -> list[PaymentResponse]:
    items: list[PaymentResponse] = []
    for row in rows:
        mode = modes.get(row.payment_mode_id) if row.payment_mode_id else None
        data = PaymentResponse.model_validate(row)
        items.append(
            data.model_copy(
                update={
                    "payment_mode_name": mode.name if mode else None,
                    "payment_mode_name_te": mode.name_te if mode else None,
                }
            )
        )
    return items


def _grouped(db: Session, model, org_id: UUID, miller_ids: list[UUID]) -> dict:
    grouped: dict = defaultdict(list)
    rows = (
        db.query(model)
        .filter(model.org_id == org_id, model.miller_id.in_(miller_ids), model.deleted_at.is_(None))
        .all()
    )
    for row in rows:
        grouped[row.miller_id].append(row)
    return grouped


def _crop_map(db: Session, org_id: UUID, ids: set[UUID]) -> dict:
    if not ids:
        return {}
    rows = db.query(CropType).filter(CropType.org_id == org_id, CropType.id.in_(ids)).all()
    return {row.id: row for row in rows}


def _mode_map(db: Session, org_id: UUID, ids: set[UUID]) -> dict:
    if not ids:
        return {}
    rows = db.query(PaymentMode).filter(PaymentMode.org_id == org_id, PaymentMode.id.in_(ids)).all()
    return {row.id: row for row in rows}


def _user_names(db: Session, user_ids: set[UUID]) -> dict[UUID, str]:
    if not user_ids:
        return {}
    rows = db.query(User.id, User.full_name).filter(User.id.in_(user_ids)).all()
    return {row.id: row.full_name for row in rows}


def _insert_paddy(db, org_id, miller_id, payload: PaddyAcceptanceWrite, actor_user_id: UUID):
    _require_crop(db, org_id, payload.crop_type_id)
    row = RiceMillerPaddyAcceptance(
        org_id=org_id,
        miller_id=miller_id,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        **payload.model_dump(),
    )
    db.add(row)
    db.flush()
    return row


def _insert_moisture(db, org_id, miller_id, payload: MoistureBandWrite, actor_user_id: UUID):
    row = RiceMillerMoistureBand(
        org_id=org_id,
        miller_id=miller_id,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        **payload.model_dump(),
    )
    db.add(row)
    db.flush()
    return row


def _insert_deduction(db, org_id, miller_id, payload: DeductionPatternWrite, actor_user_id: UUID):
    row = RiceMillerDeductionPattern(
        org_id=org_id,
        miller_id=miller_id,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        **payload.model_dump(),
    )
    db.add(row)
    db.flush()
    return row


def _insert_payment(db, org_id, miller_id, payload: PaymentWrite, actor_user_id: UUID):
    _require_payment_mode(db, org_id, payload.payment_mode_id)
    row = RiceMillerPayment(
        org_id=org_id,
        miller_id=miller_id,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        **payload.model_dump(),
    )
    db.add(row)
    db.flush()
    return row


def _get_miller(db: Session, org_id: UUID, miller_id: UUID) -> RiceMiller:
    row = (
        db.query(RiceMiller)
        .filter(RiceMiller.id == miller_id, RiceMiller.org_id == org_id, RiceMiller.deleted_at.is_(None))
        .first()
    )
    if row is None:
        raise NotFoundError("Rice miller not found")
    return row


def _get_child(db: Session, model, org_id: UUID, miller_id: UUID, row_id: UUID, label: str):
    _get_miller(db, org_id, miller_id)
    row = (
        db.query(model)
        .filter(
            model.id == row_id,
            model.org_id == org_id,
            model.miller_id == miller_id,
            model.deleted_at.is_(None),
        )
        .first()
    )
    if row is None:
        raise NotFoundError(f"{label} not found")
    return row


def _delete_child(db, model, org_id, miller_id, row_id, actor_user_id, client, entity_type, label) -> None:
    row = _get_child(db, model, org_id, miller_id, row_id, label)
    _soft_delete(row, actor_user_id)
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="DELETE",
        entity_type=entity_type,
        entity_id=row.id,
        client=client,
        summary=f"{label} removed",
    )
    db.commit()


def _require_village(db: Session, org_id: UUID, village_id: UUID | None) -> None:
    if village_id is None:
        return
    found = (
        db.query(Village.id)
        .filter(Village.id == village_id, Village.org_id == org_id, Village.deleted_at.is_(None))
        .first()
    )
    if found is None:
        raise NotFoundError("Village not found")


def _require_crop(db: Session, org_id: UUID, crop_type_id: UUID | None) -> None:
    if crop_type_id is None:
        return
    found = (
        db.query(CropType.id)
        .filter(CropType.id == crop_type_id, CropType.org_id == org_id, CropType.deleted_at.is_(None))
        .first()
    )
    if found is None:
        raise NotFoundError("Crop type not found")


def _require_payment_mode(db: Session, org_id: UUID, payment_mode_id: UUID | None) -> None:
    if payment_mode_id is None:
        return
    found = (
        db.query(PaymentMode.id)
        .filter(PaymentMode.id == payment_mode_id, PaymentMode.org_id == org_id, PaymentMode.deleted_at.is_(None))
        .first()
    )
    if found is None:
        raise NotFoundError("Payment mode not found")


def _soft_delete(entity, actor_user_id: UUID) -> None:
    entity.deleted_at = datetime.now(UTC)
    entity.updated_by = actor_user_id


def _audit(
    db: Session,
    *,
    org_id: UUID,
    actor_user_id: UUID,
    action: str,
    entity_type: str,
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
        entity_type=entity_type,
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
            entity_type=entity_type,
            entity_id=entity_id,
            device_id=client.device_id if client else None,
            client_type=client.client_type if client else None,
        )


def _audit_child(db, org_id, actor_user_id, client, action, entity_type, entity_id, payload, summary) -> None:
    after = payload.model_dump(exclude_unset=True, mode="json") if action == "UPDATE" else payload.model_dump(mode="json")
    _audit(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        after=after,
        client=client,
        summary=summary,
    )
