from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from .common import IdempotentRequest


class SLAResponse(BaseModel):
    id: str
    order_id: str
    sla_type: str
    sla_name: str
    expected_time: datetime
    actual_time: Optional[datetime] = None
    threshold_minutes: int
    actual_minutes: Optional[int] = None
    is_violated: bool = False
    violation_level: str = "normal"
    escalation_level: int = 0
    handled_at: Optional[datetime] = None
    handled_by: Optional[str] = None
    handle_result: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReassignmentRequest(IdempotentRequest):
    order_id: str
    to_engineer_id: str
    reason: str = Field(..., max_length=20)
    reason_detail: Optional[str] = None
    initiated_by: str


class ReassignmentResponse(BaseModel):
    id: str
    order_id: str
    idempotent_key: str
    from_engineer_id: Optional[str] = None
    to_engineer_id: str
    reason: str
    reason_detail: Optional[str] = None
    status: str
    previous_order_status: Optional[str] = None
    new_order_status: Optional[str] = None
    initiated_by: str
    initiated_at: datetime
    processed_at: Optional[datetime] = None
    processed_by: Optional[str] = None
    operation_sequence: int = 1
    created_at: datetime

    class Config:
        from_attributes = True


class ReassignmentCancelRequest(IdempotentRequest):
    reassignment_id: str
    cancel_reason: Optional[str] = None
    operator: str
