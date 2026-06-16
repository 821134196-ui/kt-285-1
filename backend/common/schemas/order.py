from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator


class ServiceCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None
    base_price: float = Field(0.0, ge=0)
    parent_id: Optional[str] = None
    required_skills: Optional[str] = None


class ServiceCategoryCreate(ServiceCategoryBase):
    pass


class ServiceCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    base_price: Optional[float] = Field(None, ge=0)
    required_skills: Optional[str] = None


class ServiceCategoryResponse(ServiceCategoryBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderImageBase(BaseModel):
    image_url: str = Field(..., max_length=255)
    image_type: str = Field("fault", max_length=20)
    sort_order: int = 0


class OrderImageCreate(OrderImageBase):
    pass


class OrderImageResponse(OrderImageBase):
    id: str
    order_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class OrderBase(BaseModel):
    category_id: str
    customer_name: str = Field(..., min_length=1, max_length=100)
    customer_phone: str = Field(..., min_length=7, max_length=20)

    address_province: Optional[str] = None
    address_city: Optional[str] = None
    address_district: Optional[str] = None
    address_detail: str = Field(..., min_length=1, max_length=200)
    address_latitude: Optional[float] = None
    address_longitude: Optional[float] = None

    expected_start_time: datetime
    expected_end_time: datetime

    fault_description: Optional[str] = None
    fault_level: str = Field("normal", max_length=20)

    estimated_amount: float = Field(0.0, ge=0)
    deposit_amount: float = Field(0.0, ge=0)

    remark: Optional[str] = None
    source: str = Field("app", max_length=30)

    dispatch_mode: str = Field("auto", max_length=20)

    @field_validator("expected_end_time")
    @classmethod
    def end_time_after_start(cls, v: datetime, info) -> datetime:
        start = info.data.get("expected_start_time")
        if start and v <= start:
            raise ValueError("期望结束时间必须晚于开始时间")
        return v


class OrderCreate(OrderBase):
    images: List[OrderImageCreate] = []


class OrderUpdate(BaseModel):
    customer_name: Optional[str] = Field(None, min_length=1, max_length=100)
    customer_phone: Optional[str] = Field(None, min_length=7, max_length=20)

    address_detail: Optional[str] = Field(None, min_length=1, max_length=200)
    address_latitude: Optional[float] = None
    address_longitude: Optional[float] = None

    expected_start_time: Optional[datetime] = None
    expected_end_time: Optional[datetime] = None

    fault_description: Optional[str] = None
    fault_level: Optional[str] = None
    remark: Optional[str] = None


class OrderResponse(OrderBase):
    id: str
    order_no: str
    status: str
    engineer_id: Optional[str] = None
    dispatch_time: Optional[datetime] = None
    actual_amount: float = 0.0
    payment_status: str
    payment_time: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    images: List[OrderImageResponse] = []
    category: Optional[ServiceCategoryResponse] = None

    class Config:
        from_attributes = True


class OrderListResponse(BaseModel):
    items: List[OrderResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
