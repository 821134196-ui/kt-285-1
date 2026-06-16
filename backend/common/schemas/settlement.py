from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from .common import IdempotentRequest


class SettlementDetailResponse(BaseModel):
    id: str
    settlement_id: str
    item_type: str
    item_name: str
    item_code: Optional[str] = None
    quantity: float = 1.0
    unit_price: float = 0.0
    total_price: float = 0.0
    cost_price: float = 0.0
    profit: float = 0.0
    spare_part_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CommissionResponse(BaseModel):
    id: str
    settlement_id: str
    engineer_id: str
    commission_no: str
    commission_type: str
    amount: float = 0.0
    rate: float = 0.0
    base_amount: float = 0.0
    status: str
    distributed_at: Optional[datetime] = None
    transaction_id: Optional[str] = None
    remark: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SettlementBase(BaseModel):
    payment_method: Optional[str] = None
    payment_transaction_id: Optional[str] = None
    settlement_period: Optional[str] = None
    remark: Optional[str] = None


class SettlementCreate(SettlementBase, IdempotentRequest):
    order_id: str
    service_fee: float = Field(0.0, ge=0)
    parts_fee: float = Field(0.0, ge=0)
    doorstep_fee: float = Field(0.0, ge=0)
    other_fee: float = Field(0.0, ge=0)
    discount_amount: float = Field(0.0, ge=0)
    coupon_amount: float = Field(0.0, ge=0)
    platform_commission_rate: float = Field(0.15, ge=0, le=1)


class SettlementResponse(SettlementBase):
    id: str
    order_id: str
    engineer_id: str
    settlement_no: str
    service_fee: float = 0.0
    parts_fee: float = 0.0
    doorstep_fee: float = 0.0
    other_fee: float = 0.0
    total_amount: float = 0.0
    discount_amount: float = 0.0
    coupon_amount: float = 0.0
    platform_commission_rate: float = 0.15
    platform_commission: float = 0.0
    engineer_revenue: float = 0.0
    engineer_revenue_rate: float = 0.85
    status: str
    settled_at: Optional[datetime] = None
    settled_by: Optional[str] = None
    settlement_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    details: List[SettlementDetailResponse] = []
    commissions: List[CommissionResponse] = []

    class Config:
        from_attributes = True


class SettlementListResponse(BaseModel):
    items: List[SettlementResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class SettlementExportRequest(BaseModel):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    engineer_id: Optional[str] = None
    status: Optional[str] = None
    export_format: str = Field("excel", max_length=20)
