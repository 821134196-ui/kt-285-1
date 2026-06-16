from datetime import datetime
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    SettlementCreate, SettlementResponse,
    SettlementExportRequest,
    CommissionResponse,
)
from modules.settlement import SettlementService

router = APIRouter(prefix="/api/v1/settlement", tags=["结算对账"])


@router.post("", response_model=ApiResponse[SettlementResponse])
def create_settlement(
    data: SettlementCreate,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    settlement = service.create_settlement(data)
    return ApiResponse(data=settlement)


@router.post("/{settlement_id}/confirm", response_model=ApiResponse[SettlementResponse])
def confirm_settlement(
    settlement_id: str,
    operator: str = Query(...),
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    settlement = service.confirm_settlement(settlement_id, operator)
    return ApiResponse(data=settlement)


@router.get("", response_model=ApiResponse)
def list_settlements(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    engineer_id: str = None,
    status: str = None,
    start_date: datetime = None,
    end_date: datetime = None,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, engineer_id, status, start_date, end_date)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/{settlement_id}", response_model=ApiResponse[SettlementResponse])
def get_settlement(
    settlement_id: str,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    settlement = service.get_by_id(settlement_id)
    return ApiResponse(data=settlement)


@router.get("/order/{order_id}", response_model=ApiResponse[SettlementResponse])
def get_settlement_by_order(
    order_id: str,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    settlement = service.get_by_order_id(order_id)
    return ApiResponse(data=settlement)


@router.post("/export")
def export_settlements(
    request: SettlementExportRequest,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    excel_data, filename = service.export_settlements(request)
    return Response(
        content=excel_data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/engineer/{engineer_id}/summary")
def get_engineer_summary(
    engineer_id: str,
    start_date: datetime = None,
    end_date: datetime = None,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    summary = service.summary_by_engineer(engineer_id, start_date, end_date)
    return ApiResponse(data=summary)


@router.get("/commissions", response_model=ApiResponse)
def list_commissions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    engineer_id: str = None,
    status: str = None,
    commission_type: str = None,
    db: Session = Depends(get_db),
):
    service = SettlementService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list_commissions(page_params, engineer_id, status, commission_type)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })
