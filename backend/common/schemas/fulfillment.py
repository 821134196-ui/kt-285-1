from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from .common import IdempotentRequest


class CheckInBase(BaseModel):
    checkin_type: str = Field(..., max_length=20)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_accuracy: Optional[float] = None
    photo_url: Optional[str] = None
    remark: Optional[str] = None


class CheckInRequest(CheckInBase, IdempotentRequest):
    fulfillment_id: str
    engineer_id: str


class CheckInResponse(CheckInBase):
    id: str
    fulfillment_id: str
    engineer_id: str
    checkin_time: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class SpareUsageBase(BaseModel):
    spare_part_id: str
    quantity: int = Field(..., ge=1)
    unit_price: float = Field(..., ge=0)
    usage_type: str = Field("replacement", max_length=20)


class SpareUsageRequest(SpareUsageBase, IdempotentRequest):
    fulfillment_id: str


class SpareUsageResponse(SpareUsageBase):
    id: str
    fulfillment_id: str
    total_amount: float
    is_returned: bool = False
    returned_quantity: int = 0
    returned_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AdditionalQuoteRequest(IdempotentRequest):
    fulfillment_id: str
    additional_quote_amount: float = Field(..., ge=0)
    quote_reason: str = Field(..., min_length=1, max_length=500)


class QuoteApproveRequest(IdempotentRequest):
    fulfillment_id: str
    approved: bool
    remark: Optional[str] = None


class CustomerSignatureBase(BaseModel):
    signer_name: str = Field(..., min_length=1, max_length=100)
    signer_phone: str = Field(..., min_length=7, max_length=20)
    signature_url: str = Field(..., max_length=255)
    confirmed_items: Optional[str] = None
    total_amount: float = Field(..., ge=0)


class CustomerSignatureRequest(CustomerSignatureBase, IdempotentRequest):
    fulfillment_id: str


class CustomerSignatureResponse(CustomerSignatureBase):
    id: str
    fulfillment_id: str
    signed_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class CompleteFulfillmentRequest(IdempotentRequest):
    fulfillment_id: str
    actual_work_hours: float = Field(..., ge=0)
    fault_found: Optional[str] = None
    solution_description: Optional[str] = None
    customer_remark: Optional[str] = None


class FulfillmentResponse(BaseModel):
    id: str
    order_id: str
    engineer_id: str
    status: str

    departed_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    actual_work_hours: float = 0.0
    fault_found: Optional[str] = None
    solution_description: Optional[str] = None

    needs_spare_parts: bool = False
    additional_quote_amount: float = 0.0
    quote_approved: bool = False
    quote_approved_at: Optional[datetime] = None

    rating: Optional[float] = None
    review_content: Optional[str] = None
    reviewed_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    checkin_records: List[CheckInResponse] = []
    spare_usages: List[SpareUsageResponse] = []
    signature: Optional[CustomerSignatureResponse] = None

    class Config:
        from_attributes = True
