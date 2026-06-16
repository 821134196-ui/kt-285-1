from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    WarehouseCreate, WarehouseResponse,
    SparePartCreate, SparePartUpdate, SparePartResponse,
    StockInRequest, StockOutRequest, StockReturnRequest, StockTransactionResponse,
)
from modules.spares import SpareService

router = APIRouter(prefix="/api/v1/spares", tags=["备件库存"])


@router.post("/warehouses", response_model=ApiResponse[WarehouseResponse])
def create_warehouse(
    data: WarehouseCreate,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    warehouse = service.create_warehouse(data)
    return ApiResponse(data=warehouse)


@router.get("/warehouses", response_model=ApiResponse[list[WarehouseResponse]])
def list_warehouses(
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    warehouses = service.list_warehouses()
    return ApiResponse(data=warehouses)


@router.post("", response_model=ApiResponse[SparePartResponse])
def create_spare(
    data: SparePartCreate,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spare = service.create_spare(data)
    return ApiResponse(data=spare)


@router.get("", response_model=ApiResponse)
def list_spares(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    category: str = None,
    warehouse_id: str = None,
    low_stock_only: bool = False,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list_spares(page_params, category, warehouse_id, low_stock_only)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/low-stock", response_model=ApiResponse[list[SparePartResponse]])
def check_low_stock(
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spares = service.check_low_stock()
    return ApiResponse(data=spares)


@router.get("/{spare_id}", response_model=ApiResponse[SparePartResponse])
def get_spare(
    spare_id: str,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spare = service.get_spare_by_id(spare_id)
    return ApiResponse(data=spare)


@router.put("/{spare_id}", response_model=ApiResponse[SparePartResponse])
def update_spare(
    spare_id: str,
    data: SparePartUpdate,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spare = service.update_spare(spare_id, data)
    return ApiResponse(data=spare)


@router.post("/stock-in", response_model=ApiResponse[StockTransactionResponse])
def stock_in(
    request: StockInRequest,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    txn = service.stock_in(
        spare_part_id=request.spare_part_id,
        quantity=request.quantity,
        unit_price=request.unit_price,
        warehouse_id=request.warehouse_id,
        operator_id=request.operator_id,
        operator_name=request.operator_name,
        remark=request.remark,
        request_id=request.request_id,
    )
    return ApiResponse(data=txn)


@router.post("/stock-out", response_model=ApiResponse[StockTransactionResponse])
def stock_out(
    request: StockOutRequest,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    txn = service.stock_out(
        spare_part_id=request.spare_part_id,
        quantity=request.quantity,
        unit_price=request.unit_price,
        warehouse_id=request.warehouse_id,
        reference_type=request.reference_type,
        reference_id=request.reference_id,
        operator_id=request.operator_id,
        operator_name=request.operator_name,
        remark=request.remark,
        request_id=request.request_id,
    )
    return ApiResponse(data=txn)


@router.post("/stock-return", response_model=ApiResponse[StockTransactionResponse])
def stock_return(
    request: StockReturnRequest,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    txn = service.stock_return(
        spare_part_id=request.spare_usage_id,
        quantity=request.return_quantity,
        operator_id=request.operator_id,
        operator_name=request.operator_name,
        remark=request.remark,
        request_id=request.request_id,
    )
    return ApiResponse(data=txn)


@router.post("/{spare_id}/reserve", response_model=ApiResponse[SparePartResponse])
def reserve_stock(
    spare_id: str,
    quantity: int = Query(..., ge=1),
    request_id: str = Query(...),
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spare = service.reserve_stock(spare_id, quantity, request_id)
    return ApiResponse(data=spare)


@router.post("/{spare_id}/release", response_model=ApiResponse[SparePartResponse])
def release_reserved_stock(
    spare_id: str,
    quantity: int = Query(..., ge=1),
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    spare = service.release_reserved_stock(spare_id, quantity)
    return ApiResponse(data=spare)


@router.get("/transactions", response_model=ApiResponse)
def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    spare_part_id: str = None,
    transaction_type: str = None,
    reference_type: str = None,
    reference_id: str = None,
    db: Session = Depends(get_db),
):
    service = SpareService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list_transactions(
        page_params, spare_part_id, transaction_type, reference_type, reference_id
    )
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })
