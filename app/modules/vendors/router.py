from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.client_context import ClientContext, get_client_context
from app.core.dependencies import CurrentUserContext, get_db, require_permission
from app.modules.vendors import service
from app.modules.vendors.schemas import (
    BUYS_PATTERN,
    RELIABILITY_PATTERN,
    VendorCreateRequest,
    VendorListResponse,
    VendorResponse,
    VendorUpdateRequest,
)
from app.shared.schemas.common import APIResponse, MessageResponse

router = APIRouter(tags=["Vendors"])


def _to_response(row, modes, villages, users) -> VendorResponse:
    mode = modes.get(row.payment_mode_id)
    data = VendorResponse.model_validate(row)
    return data.model_copy(
        update={
            "payment_mode_name": mode.name if mode else None,
            "payment_mode_code": mode.code if mode else None,
            "village_name": villages.get(row.village_id) if row.village_id else None,
            "created_by_name": users.get(row.created_by) if row.created_by else None,
            "updated_by_name": users.get(row.updated_by) if row.updated_by else None,
        }
    )


@router.get("/vendors", response_model=APIResponse[VendorListResponse])
def list_vendors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=200),
    buys: str | None = Query(default=None, pattern=BUYS_PATTERN),
    reliability: str | None = Query(default=None, pattern=RELIABILITY_PATTERN),
    payment_mode_id: UUID | None = None,
    objective: str | None = Query(default=None, max_length=200),
    requirements: str | None = Query(default=None, max_length=200),
    is_active: bool | None = None,
    ctx: CurrentUserContext = Depends(require_permission("vendors:read")),
    db: Session = Depends(get_db),
):
    items, total = service.list_vendors(
        db,
        ctx.user.org_id,
        page=page,
        page_size=page_size,
        q=q,
        buys=buys,
        reliability=reliability,
        payment_mode_id=payment_mode_id,
        objective=objective,
        requirements=requirements,
        is_active=is_active,
    )
    modes, villages, users = service.label_maps(db, items)
    return APIResponse(
        data=VendorListResponse(
            items=[_to_response(row, modes, villages, users) for row in items],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/vendors", response_model=APIResponse[VendorResponse], status_code=201)
def create_vendor(
    payload: VendorCreateRequest,
    ctx: CurrentUserContext = Depends(require_permission("vendors:create")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.create_vendor(db, ctx.user.org_id, payload, ctx.user.id, client)
    modes, villages, users = service.label_maps(db, [row])
    return APIResponse(data=_to_response(row, modes, villages, users))


@router.patch("/vendors/{row_id}", response_model=APIResponse[VendorResponse])
def update_vendor(
    row_id: UUID,
    payload: VendorUpdateRequest,
    ctx: CurrentUserContext = Depends(require_permission("vendors:update")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    row = service.update_vendor(db, ctx.user.org_id, row_id, payload, ctx.user.id, client)
    modes, villages, users = service.label_maps(db, [row])
    return APIResponse(data=_to_response(row, modes, villages, users))


@router.delete("/vendors/{row_id}", response_model=APIResponse[MessageResponse])
def delete_vendor(
    row_id: UUID,
    ctx: CurrentUserContext = Depends(require_permission("vendors:delete")),
    client: ClientContext = Depends(get_client_context),
    db: Session = Depends(get_db),
):
    service.delete_vendor(db, ctx.user.org_id, row_id, ctx.user.id, client)
    return APIResponse(data=MessageResponse(message="Vendor deleted"))
