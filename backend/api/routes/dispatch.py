from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    DispatchRequest, DispatchResponse,
    DispatchAcceptRequest, DispatchRejectRequest,
    GrabOrderRequest,
)
from modules.dispatch import DispatchService

router = APIRouter(prefix="/api/v1/dispatch", tags=["派单管理"])


@router.post("/auto", response_model=ApiResponse[list[DispatchResponse]])
def auto_dispatch(
    request: DispatchRequest,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    dispatches = service.auto_dispatch(request)
    return ApiResponse(data=dispatches)


@router.post("/accept", response_model=ApiResponse[DispatchResponse])
def accept_dispatch(
    request: DispatchAcceptRequest,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    dispatch = service.accept(request)
    return ApiResponse(data=dispatch)


@router.post("/reject", response_model=ApiResponse[DispatchResponse])
def reject_dispatch(
    request: DispatchRejectRequest,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    dispatch = service.reject(request)
    return ApiResponse(data=dispatch)


@router.post("/grab", response_model=ApiResponse[DispatchResponse])
def grab_order(
    request: GrabOrderRequest,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    dispatch = service.grab_order(request)
    return ApiResponse(data=dispatch)


@router.get("", response_model=ApiResponse)
def list_dispatches(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    order_id: str = None,
    engineer_id: str = None,
    dispatch_status: str = None,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, order_id, engineer_id, dispatch_status)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/{dispatch_id}", response_model=ApiResponse[DispatchResponse])
def get_dispatch(
    dispatch_id: str,
    db: Session = Depends(get_db),
):
    service = DispatchService(db)
    dispatch = service.get_by_id(dispatch_id)
    return ApiResponse(data=dispatch)
