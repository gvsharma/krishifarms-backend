"""Rice miller finder routes. org_id comes from the JWT only."""

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.client_context import ClientContext, get_client_context
from app.core.dependencies import CurrentUserContext, get_db, require_permission
from app.modules.rice_millers import service
from app.modules.rice_millers.schemas import (
    DeductionListResponse,
    DeductionPatternResponse,
    DeductionPatternUpdate,
    DeductionPatternWrite,
    MoistureBandResponse,
    MoistureBandUpdate,
    MoistureBandWrite,
    MoistureListResponse,
    PaddyAcceptanceResponse,
    PaddyAcceptanceUpdate,
    PaddyAcceptanceWrite,
    PaddyListResponse,
    PaymentListResponse,
    PaymentResponse,
    PaymentUpdate,
    PaymentWrite,
    RiceMillerDetail,
    RiceMillerListResponse,
    RiceMillerUpdate,
    RiceMillerWrite,
)
from app.shared.schemas.common import APIResponse, MessageResponse

router = APIRouter(tags=["Rice Millers"])

_TERMS = "^(one_week|10_days|2_weeks|20_days|custom)$"
_RATING = "^(unrated|low|fair|good|excellent)$"
_SORT = "^(-?name|-?credibility_score)$"


@router.get("/rice-millers", response_model=APIResponse[RiceMillerListResponse])
def list_rice_millers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=200),
    paddy_type: str | None = Query(default=None, max_length=120),
    crop_type_id: UUID | None = None,
    moisture_pct: Decimal | None = Query(default=None, ge=0, le=100),
    min_credibility_score: Decimal | None = Query(default=None, ge=0, le=100),
    credibility_rating: str | None = Query(default=None, pattern=_RATING),
    payment_terms: str | None = Query(default=None, pattern=_TERMS),
    village_id: UUID | None = None,
    is_active: bool | None = None,
    sort: str = Query(default="name", pattern=_SORT),
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    items, total = service.list_rice_millers(
        db,
        ctx.user.org_id,
        page=page,
        page_size=page_size,
        q=q,
        paddy_type=paddy_type,
        crop_type_id=crop_type_id,
        moisture_pct=moisture_pct,
        min_credibility_score=min_credibility_score,
        credibility_rating=credibility_rating,
        payment_terms=payment_terms,
        village_id=village_id,
        is_active=is_active,
        sort=sort,
    )
    return APIResponse(
        data=RiceMillerListResponse(items=items, total=total, page=page, page_size=page_size)
    )


@router.post("/rice-millers", response_model=APIResponse[RiceMillerDetail], status_code=201)
def create_rice_miller(
    payload: RiceMillerWrite,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:create")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_rice_miller(db, ctx.user.org_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.get("/rice-millers/{miller_id}", response_model=APIResponse[RiceMillerDetail])
def get_rice_miller(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    return APIResponse(data=service.get_rice_miller(db, ctx.user.org_id, miller_id))


@router.patch("/rice-millers/{miller_id}", response_model=APIResponse[RiceMillerDetail])
def update_rice_miller(
    miller_id: UUID,
    payload: RiceMillerUpdate,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_rice_miller(db, ctx.user.org_id, miller_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.delete("/rice-millers/{miller_id}", response_model=APIResponse[MessageResponse])
def delete_rice_miller(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_rice_miller(db, ctx.user.org_id, miller_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Rice miller deleted"))


@router.get("/rice-millers/{miller_id}/paddy-types", response_model=APIResponse[PaddyListResponse])
def list_paddy_types(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    items = service.list_paddy(db, ctx.user.org_id, miller_id)
    return APIResponse(data=PaddyListResponse(items=items))


@router.post(
    "/rice-millers/{miller_id}/paddy-types",
    response_model=APIResponse[PaddyAcceptanceResponse],
    status_code=201,
)
def create_paddy_type(
    miller_id: UUID,
    payload: PaddyAcceptanceWrite,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_paddy(db, ctx.user.org_id, miller_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.patch(
    "/rice-millers/{miller_id}/paddy-types/{row_id}",
    response_model=APIResponse[PaddyAcceptanceResponse],
)
def update_paddy_type(
    miller_id: UUID,
    row_id: UUID,
    payload: PaddyAcceptanceUpdate,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_paddy(db, ctx.user.org_id, miller_id, row_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.delete("/rice-millers/{miller_id}/paddy-types/{row_id}", response_model=APIResponse[MessageResponse])
def delete_paddy_type(
    miller_id: UUID,
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_paddy(db, ctx.user.org_id, miller_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Paddy type removed"))


@router.get("/rice-millers/{miller_id}/moisture-bands", response_model=APIResponse[MoistureListResponse])
def list_moisture_bands(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    items = service.list_moisture(db, ctx.user.org_id, miller_id)
    return APIResponse(data=MoistureListResponse(items=items))


@router.post(
    "/rice-millers/{miller_id}/moisture-bands",
    response_model=APIResponse[MoistureBandResponse],
    status_code=201,
)
def create_moisture_band(
    miller_id: UUID,
    payload: MoistureBandWrite,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_moisture(db, ctx.user.org_id, miller_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.patch(
    "/rice-millers/{miller_id}/moisture-bands/{row_id}",
    response_model=APIResponse[MoistureBandResponse],
)
def update_moisture_band(
    miller_id: UUID,
    row_id: UUID,
    payload: MoistureBandUpdate,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_moisture(db, ctx.user.org_id, miller_id, row_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.delete(
    "/rice-millers/{miller_id}/moisture-bands/{row_id}",
    response_model=APIResponse[MessageResponse],
)
def delete_moisture_band(
    miller_id: UUID,
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_moisture(db, ctx.user.org_id, miller_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Moisture band removed"))


@router.get(
    "/rice-millers/{miller_id}/deduction-patterns",
    response_model=APIResponse[DeductionListResponse],
)
def list_deduction_patterns(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    items = service.list_deductions(db, ctx.user.org_id, miller_id)
    return APIResponse(data=DeductionListResponse(items=items))


@router.post(
    "/rice-millers/{miller_id}/deduction-patterns",
    response_model=APIResponse[DeductionPatternResponse],
    status_code=201,
)
def create_deduction_pattern(
    miller_id: UUID,
    payload: DeductionPatternWrite,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_deduction(db, ctx.user.org_id, miller_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.patch(
    "/rice-millers/{miller_id}/deduction-patterns/{row_id}",
    response_model=APIResponse[DeductionPatternResponse],
)
def update_deduction_pattern(
    miller_id: UUID,
    row_id: UUID,
    payload: DeductionPatternUpdate,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_deduction(db, ctx.user.org_id, miller_id, row_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.delete(
    "/rice-millers/{miller_id}/deduction-patterns/{row_id}",
    response_model=APIResponse[MessageResponse],
)
def delete_deduction_pattern(
    miller_id: UUID,
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_deduction(db, ctx.user.org_id, miller_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Deduction pattern removed"))


@router.get("/rice-millers/{miller_id}/payments", response_model=APIResponse[PaymentListResponse])
def list_miller_payments(
    miller_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:read")),
    db: Session = Depends(get_db),
):
    items, received, paid = service.list_payments(db, ctx.user.org_id, miller_id)
    return APIResponse(data=PaymentListResponse(items=items, received_inr=received, paid_inr=paid))


@router.post(
    "/rice-millers/{miller_id}/payments",
    response_model=APIResponse[PaymentResponse],
    status_code=201,
)
def create_miller_payment(
    miller_id: UUID,
    payload: PaymentWrite,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_payment(db, ctx.user.org_id, miller_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.patch(
    "/rice-millers/{miller_id}/payments/{row_id}",
    response_model=APIResponse[PaymentResponse],
)
def update_miller_payment(
    miller_id: UUID,
    row_id: UUID,
    payload: PaymentUpdate,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_payment(db, ctx.user.org_id, miller_id, row_id, payload, ctx.user.id, client)
    return APIResponse(data=row)


@router.delete(
    "/rice-millers/{miller_id}/payments/{row_id}",
    response_model=APIResponse[MessageResponse],
)
def delete_miller_payment(
    miller_id: UUID,
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("rice_millers:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_payment(db, ctx.user.org_id, miller_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Payment removed"))
