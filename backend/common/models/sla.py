from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, Text, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel


class SLARecord(BaseModel):
    __tablename__ = "sla_records"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, index=True)

    sla_type = Column(String(30), nullable=False)
    sla_name = Column(String(100), nullable=False)

    expected_time = Column(DateTime, nullable=False)
    actual_time = Column(DateTime, nullable=True)

    threshold_minutes = Column(Integer, nullable=False)
    actual_minutes = Column(Integer, nullable=True)

    is_violated = Column(Boolean, default=False)
    violation_level = Column(String(20), default="normal")

    escalation_level = Column(Integer, default=0)
    handled_at = Column(DateTime, nullable=True)
    handled_by = Column(String(36))
    handle_result = Column(String(500))

    order = relationship("Order", back_populates="sla_records")


class ReassignmentRecord(BaseModel):
    __tablename__ = "reassignment_records"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, index=True)

    idempotent_key = Column(String(64), unique=True, nullable=False, index=True)

    from_engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=True)
    to_engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False)

    reason = Column(String(20), nullable=False)
    reason_detail = Column(String(500))

    status = Column(String(20), default="pending", index=True)

    previous_order_status = Column(String(30))
    new_order_status = Column(String(30))

    initiated_by = Column(String(36), nullable=False)
    initiated_at = Column(DateTime, nullable=False)

    processed_at = Column(DateTime, nullable=True)
    processed_by = Column(String(36))

    operation_sequence = Column(Integer, default=1)

    order = relationship("Order", back_populates="reassignments")
    from_engineer = relationship("Engineer", foreign_keys=[from_engineer_id])
    to_engineer = relationship("Engineer", foreign_keys=[to_engineer_id])
