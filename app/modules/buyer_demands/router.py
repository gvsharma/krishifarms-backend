from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.client_context import ClientContext, get_client_context
from app.core.dependencies import CurrentUserContext, get_db, require_permission
from app.modules.buyer_demands import service
from app.modules.buyer_demands.models import COMMODITIES
from app.modules.buyer_demands.schemas import (
    COMMODITY_PATTERN,
    CORN_CONDITION_PATTERN,
    BuyerDemandCommodityResponse,
    BuyerDemandCreateRequest,
    BuyerDemandListResponse,
    BuyerDemandResponse,
    BuyerDemandUpdateRequest,
)
from app.shared.schemas.common import APIResponse, MessageResponse

router = APIRouter(tags=["Buyer demands"])


def _to_response(row, villages: dict, users: dict) -> BuyerDemandResponse:
    data = BuyerDemandResponse.model_validate(row)
    lines = [
        BuyerDemandCommodityResponse.model_validate(line)
        for line in row.commodities
        if line.deleted_at is None
    ]
    lines.sort(key=lambda line: COMMODITIES.index(line.commodity))
    return data.model_copy(
        update={
            "commodities": lines,
            "village_name": villages.get(row.village_id) if row.village_id else None,
            "created_by_name": users.get(row.created_by) if row.created_by else None,
            "updated_by_name": users.get(row.updated_by) if row.updated_by else None,
        }
    )


@router.get("/buyer-demands", response_model=APIResponse[BuyerDemandListResponse])
def list_buyer_demands(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=200),
    commodity: str | None = Query(default=None, pattern=COMMODITY_PATTERN),
    corn_condition: str | None = Query(default=None, pattern=CORN_CONDITION_PATTERN),
    is_active: bool | None = None,
    ctx: CurrentUserContext = Depends(require_permission("buyer_demands:read")),
    db: Session = Depends(get_db),
):
    items, total = service.list_buyer_demands(
        db,
        ctx.user.org_id,
        page=page,
        page_size=page_size,
        q=q,
        commodity=commodity,
        corn_condition=corn_condition,
        is_active=is_active,
    )
    villages, users = service.label_maps(db, items)
    return APIResponse(
        data=BuyerDemandListResponse(
            items=[_to_response(row, villages, users) for row in items],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/buyer-demands", response_model=APIResponse[BuyerDemandResponse], status_code=201)
def create_buyer_demand(
    payload: BuyerDemandCreateRequest,
    ctx: CurrentUserContext = Depends(require_permission("buyer_demands:create")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_buyer_demand(db, ctx.user.org_id, payload, ctx.user.id, client)
    villages, users = service.label_maps(db, [row])
    return APIResponse(data=_to_response(row, villages, users))


@router.patch("/buyer-demands/{row_id}", response_model=APIResponse[BuyerDemandResponse])
def update_buyer_demand(
    row_id: UUID,
    payload: BuyerDemandUpdateRequest,
    ctx: CurrentUserContext = Depends(require_permission("buyer_demands:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_buyer_demand(db, ctx.user.org_id, row_id, payload, ctx.user.id, client)
    villages, users = service.label_maps(db, [row])
    return APIResponse(data=_to_response(row, villages, users))


@router.delete("/buyer-demands/{row_id}", response_model=APIResponse[MessageResponse])
def delete_buyer_demand(
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("buyer_demands:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_buyer_demand(db, ctx.user.org_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Buyer demand deleted"))
