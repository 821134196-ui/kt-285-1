from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from .common import IdempotentRequest


class DispatchScoreResponse(BaseModel):
    id: str
    dimension: str
    sub_dimension: Optional[str] = None
    raw_value: float
    normalized_value: float
    weight: float
    weighted_score: float
    explanation: Optional[str] = None
    sort_order: int

    class Config:
        from_attributes = True


class DispatchResponse(BaseModel):
    id: str
    order_id: str
    engineer_id: str
    dispatch_mode: str
    dispatch_status: str
    score: float
    score_details: Optional[str] = None
    accepted_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None
    reject_reason: Optional[str] = None
    expired_at: Optional[datetime] = None
    is_timeout: bool = False
    dispatched_by: Optional[str] = None
    created_at: datetime

    scores: List[DispatchScoreResponse] = []

    class Config:
        from_attributes = True


class DispatchRequest(IdempotentRequest):
    order_id: str
    dispatch_mode: str = Field("auto", max_length=20)
    top_n: int = Field(3, ge=1, le=10)


class DispatchAcceptRequest(IdempotentRequest):
    dispatch_id: str


class DispatchRejectRequest(IdempotentRequest):
    dispatch_id: str
    reject_reason: str = Field(..., min_length=1, max_length=500)


class GrabOrderRequest(IdempotentRequest):
    order_id: str
    engineer_id: str
