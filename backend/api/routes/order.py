from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    ServiceCategoryCreate, ServiceCategoryUpdate, ServiceCategoryResponse,
    OrderCreate, OrderUpdate, OrderResponse,
    IdempotentRequest,
)
from modules.order import OrderService, ServiceCategoryService

router = APIRouter(prefix="/api/v1/orders", tags=["订单管理"])


@router.post("/categories", response_model=ApiResponse[ServiceCategoryResponse])
def create_category(
    data: ServiceCategoryCreate,
    db: Session = Depends(get_db),
):
    service = ServiceCategoryService(db)
    category = service.create(data)
    return ApiResponse(data=category)


@router.get("/categories", response_model=ApiResponse)
def list_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    db: Session = Depends(get_db),
):
    service = ServiceCategoryService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/categories/{category_id}", response_model=ApiResponse[ServiceCategoryResponse])
def get_category(
    category_id: str,
    db: Session = Depends(get_db),
):
    service = ServiceCategoryService(db)
    category = service.get_by_id(category_id)
    return ApiResponse(data=category)


@router.put("/categories/{category_id}", response_model=ApiResponse[ServiceCategoryResponse])
def update_category(
    category_id: str,
    data: ServiceCategoryUpdate,
    db: Session = Depends(get_db),
):
    service = ServiceCategoryService(db)
    category = service.update(category_id, data)
    return ApiResponse(data=category)


@router.post("", response_model=ApiResponse[OrderResponse])
def create_order(
    data: OrderCreate,
    request_id: str = Query(..., description="幂等请求ID"),
    db: Session = Depends(get_db),
):
    service = OrderService(db)
    order = service.create(data, request_id)
    return ApiResponse(data=order)


@router.get("", response_model=ApiResponse)
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    status: str = None,
    engineer_id: str = None,
    customer_phone: str = None,
    db: Session = Depends(get_db),
):
    service = OrderService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, status, engineer_id, customer_phone)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/{order_id}", response_model=ApiResponse[OrderResponse])
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
):
    service = OrderService(db)
    order = service.get_by_id(order_id)
    return ApiResponse(data=order)


@router.put("/{order_id}", response_model=ApiResponse[OrderResponse])
def update_order(
    order_id: str,
    data: OrderUpdate,
    db: Session = Depends(get_db),
):
    service = OrderService(db)
    order = service.update(order_id, data)
    return ApiResponse(data=order)


@router.post("/{order_id}/cancel", response_model=ApiResponse[OrderResponse])
def cancel_order(
    order_id: str,
    cancel_reason: str,
    operator: str,
    db: Session = Depends(get_db),
):
    service = OrderService(db)
    order = service.cancel(order_id, cancel_reason, operator)
    return ApiResponse(data=order)
