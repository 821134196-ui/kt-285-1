from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    CheckInRequest, CheckInResponse,
    SpareUsageRequest, SpareUsageResponse,
    AdditionalQuoteRequest, QuoteApproveRequest,
    CustomerSignatureRequest, CustomerSignatureResponse,
    CompleteFulfillmentRequest, FulfillmentResponse,
)
from modules.fulfillment import FulfillmentService

router = APIRouter(prefix="/api/v1/fulfillment", tags=["现场履约"])


@router.post("/checkin", response_model=ApiResponse[CheckInResponse])
def check_in(
    request: CheckInRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    checkin = service.check_in(request)
    return ApiResponse(data=checkin)


@router.post("/spare-usage", response_model=ApiResponse[SpareUsageResponse])
def add_spare_usage(
    request: SpareUsageRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    usage = service.add_spare_usage(request)
    return ApiResponse(data=usage)


@router.post("/spare-usage/{usage_id}/return", response_model=ApiResponse[SpareUsageResponse])
def return_spare(
    usage_id: str,
    return_quantity: int = Query(..., ge=1),
    operator: str = Query(...),
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    usage = service.return_spare(usage_id, return_quantity, operator)
    return ApiResponse(data=usage)


@router.post("/quote", response_model=ApiResponse[FulfillmentResponse])
def submit_quote(
    request: AdditionalQuoteRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    fulfillment = service.submit_quote(request)
    return ApiResponse(data=fulfillment)


@router.post("/quote/approve", response_model=ApiResponse[FulfillmentResponse])
def approve_quote(
    request: QuoteApproveRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    fulfillment = service.approve_quote(request)
    return ApiResponse(data=fulfillment)


@router.post("/signature", response_model=ApiResponse[CustomerSignatureResponse])
def sign_confirm(
    request: CustomerSignatureRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    signature = service.sign_confirm(request)
    return ApiResponse(data=signature)


@router.post("/complete", response_model=ApiResponse[FulfillmentResponse])
def complete_fulfillment(
    request: CompleteFulfillmentRequest,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    fulfillment = service.complete(request)
    return ApiResponse(data=fulfillment)


@router.get("", response_model=ApiResponse)
def list_fulfillments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    engineer_id: str = None,
    status: str = None,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, engineer_id, status)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/{fulfillment_id}", response_model=ApiResponse[FulfillmentResponse])
def get_fulfillment(
    fulfillment_id: str,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    fulfillment = service.get_by_id(fulfillment_id)
    return ApiResponse(data=fulfillment)


@router.get("/order/{order_id}", response_model=ApiResponse[FulfillmentResponse])
def get_fulfillment_by_order(
    order_id: str,
    db: Session = Depends(get_db),
):
    service = FulfillmentService(db)
    fulfillment = service.get_by_order_id(order_id)
    return ApiResponse(data=fulfillment)
