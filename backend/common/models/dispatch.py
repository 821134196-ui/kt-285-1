from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, Boolean, Text
from sqlalchemy.orm import relationship

from .base import BaseModel


class DispatchRecord(BaseModel):
    __tablename__ = "dispatch_records"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, index=True)
    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)

    dispatch_mode = Column(String(20), default="auto")
    dispatch_status = Column(String(20), default="pending", index=True)

    score = Column(Float, default=0.0)
    score_details = Column(Text)

    accepted_at = Column(DateTime, nullable=True)
    rejected_at = Column(DateTime, nullable=True)
    reject_reason = Column(String(500))

    expired_at = Column(DateTime, nullable=True)
    is_timeout = Column(Boolean, default=False)

    dispatched_by = Column(String(36))

    order = relationship("Order", back_populates="dispatches")
    engineer = relationship("Engineer", back_populates="dispatched_records")
    scores = relationship("DispatchScore", back_populates="dispatch")


class DispatchScore(BaseModel):
    __tablename__ = "dispatch_scores"

    dispatch_id = Column(String(36), ForeignKey("dispatch_records.id"), nullable=False, index=True)

    dimension = Column(String(30), nullable=False)
    sub_dimension = Column(String(50))
    raw_value = Column(Float, default=0.0)
    normalized_value = Column(Float, default=0.0)
    weight = Column(Float, default=0.0)
    weighted_score = Column(Float, default=0.0)
    explanation = Column(String(500))

    sort_order = Column(Integer, default=0)

    dispatch = relationship("DispatchRecord", back_populates="scores")
