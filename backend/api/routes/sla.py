from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    ReassignmentRequest, ReassignmentResponse, ReassignmentCancelRequest,
    SLAResponse,
)
from modules.sla import SLAService, ReassignmentService

router = APIRouter(prefix="/api/v1/sla", tags=["SLA与改派"])


@router.post("/reassignment", response_model=ApiResponse[ReassignmentResponse])
def request_reassignment(
    request: ReassignmentRequest,
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    reassignment = service.request_reassignment(request)
    return ApiResponse(data=reassignment)


@router.post("/reassignment/{reassignment_id}/approve", response_model=ApiResponse[ReassignmentResponse])
def approve_reassignment(
    reassignment_id: str,
    operator: str = Query(...),
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    reassignment = service.process_reassignment(reassignment_id, operator, approve=True)
    return ApiResponse(data=reassignment)


@router.post("/reassignment/{reassignment_id}/reject", response_model=ApiResponse[ReassignmentResponse])
def reject_reassignment(
    reassignment_id: str,
    operator: str = Query(...),
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    reassignment = service.process_reassignment(reassignment_id, operator, approve=False)
    return ApiResponse(data=reassignment)


@router.post("/reassignment/cancel", response_model=ApiResponse[ReassignmentResponse])
def cancel_reassignment(
    request: ReassignmentCancelRequest,
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    reassignment = service.cancel_reassignment(request)
    return ApiResponse(data=reassignment)


@router.get("/reassignment", response_model=ApiResponse)
def list_reassignments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    order_id: str = None,
    from_engineer_id: str = None,
    to_engineer_id: str = None,
    status: str = None,
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, order_id, from_engineer_id, to_engineer_id, status)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/reassignment/{reassignment_id}", response_model=ApiResponse[ReassignmentResponse])
def get_reassignment(
    reassignment_id: str,
    db: Session = Depends(get_db),
):
    service = ReassignmentService(db)
    reassignment = service.get_by_id(reassignment_id)
    return ApiResponse(data=reassignment)


@router.post("/check-violations", response_model=ApiResponse[list[SLAResponse]])
def check_sla_violations(
    db: Session = Depends(get_db),
):
    service = SLAService(db)
    violations = service.check_sla_violations()
    return ApiResponse(data=violations)


@router.get("", response_model=ApiResponse)
def list_slas(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    order_id: str = None,
    is_violated: bool = None,
    escalation_level: int = None,
    db: Session = Depends(get_db),
):
    service = SLAService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, order_id, is_violated, escalation_level)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.post("/{sla_id}/complete", response_model=ApiResponse[SLAResponse])
def complete_sla(
    sla_id: str,
    operator: str = None,
    db: Session = Depends(get_db),
):
    service = SLAService(db)
    sla = service.complete_sla(sla_id, operator)
    return ApiResponse(data=sla)
