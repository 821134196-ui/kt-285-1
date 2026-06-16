from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from .common import IdempotentRequest


class WarehouseBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=50)
    province: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    address: Optional[str] = None
    manager_id: Optional[str] = None
    phone: Optional[str] = None
    status: str = "active"


class WarehouseCreate(WarehouseBase):
    pass


class WarehouseResponse(WarehouseBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True


class SparePartBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=50)
    barcode: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    specification: Optional[str] = None
    unit: str = "pcs"
    cost_price: float = Field(0.0, ge=0)
    sale_price: float = Field(0.0, ge=0)
    stock_quantity: int = 0
    min_stock: int = 0
    max_stock: int = 1000
    warehouse_id: Optional[str] = None
    status: str = "active"
    description: Optional[str] = None
    image_url: Optional[str] = None


class SparePartCreate(SparePartBase):
    pass


class SparePartUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    barcode: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    specification: Optional[str] = None
    cost_price: Optional[float] = Field(None, ge=0)
    sale_price: Optional[float] = Field(None, ge=0)
    min_stock: Optional[int] = None
    max_stock: Optional[int] = None
    status: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None


class SparePartResponse(SparePartBase):
    id: str
    reserved_quantity: int = 0
    available_quantity: int = 0
    created_at: datetime
    updated_at: datetime

    warehouse: Optional[WarehouseResponse] = None

    class Config:
        from_attributes = True


class SparePartListResponse(BaseModel):
    items: List[SparePartResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class StockInRequest(IdempotentRequest):
    spare_part_id: str
    quantity: int = Field(..., ge=1)
    unit_price: float = Field(0.0, ge=0)
    warehouse_id: Optional[str] = None
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None
    remark: Optional[str] = None


class StockOutRequest(IdempotentRequest):
    spare_part_id: str
    quantity: int = Field(..., ge=1)
    unit_price: float = Field(0.0, ge=0)
    warehouse_id: Optional[str] = None
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None
    remark: Optional[str] = None


class StockReturnRequest(IdempotentRequest):
    spare_usage_id: str
    return_quantity: int = Field(..., ge=1)
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None
    remark: Optional[str] = None


class StockTransactionResponse(BaseModel):
    id: str
    spare_part_id: str
    warehouse_id: Optional[str] = None
    transaction_type: str
    transaction_no: str
    quantity_before: int
    quantity_change: int
    quantity_after: int
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    unit_price: float = 0.0
    total_amount: float = 0.0
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None
    remark: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
