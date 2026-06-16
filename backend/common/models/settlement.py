from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, Text, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel


class Settlement(BaseModel):
    __tablename__ = "settlements"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, unique=True, index=True)
    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)

    settlement_no = Column(String(50), unique=True, nullable=False, index=True)

    service_fee = Column(Float, default=0.0)
    parts_fee = Column(Float, default=0.0)
    doorstep_fee = Column(Float, default=0.0)
    other_fee = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)

    discount_amount = Column(Float, default=0.0)
    coupon_amount = Column(Float, default=0.0)

    platform_commission_rate = Column(Float, default=0.15)
    platform_commission = Column(Float, default=0.0)

    engineer_revenue = Column(Float, default=0.0)
    engineer_revenue_rate = Column(Float, default=0.85)

    payment_method = Column(String(30))
    payment_transaction_id = Column(String(100))

    status = Column(String(20), default="pending", index=True)

    settled_at = Column(DateTime, nullable=True)
    settled_by = Column(String(36))

    settlement_period = Column(String(20))
    settlement_date = Column(DateTime, nullable=True)

    remark = Column(String(500))

    order = relationship("Order", back_populates="settlement")
    engineer = relationship("Engineer")
    details = relationship("SettlementDetail", back_populates="settlement")
    commissions = relationship("CommissionRecord", back_populates="settlement")


class SettlementDetail(BaseModel):
    __tablename__ = "settlement_details"

    settlement_id = Column(String(36), ForeignKey("settlements.id"), nullable=False, index=True)

    item_type = Column(String(30), nullable=False)
    item_name = Column(String(200), nullable=False)
    item_code = Column(String(50))

    quantity = Column(Float, default=1.0)
    unit_price = Column(Float, default=0.0)
    total_price = Column(Float, default=0.0)

    cost_price = Column(Float, default=0.0)
    profit = Column(Float, default=0.0)

    spare_part_id = Column(String(36), ForeignKey("spare_parts.id"), nullable=True)

    settlement = relationship("Settlement", back_populates="details")
    spare_part = relationship("SparePart")


class CommissionRecord(BaseModel):
    __tablename__ = "commission_records"

    settlement_id = Column(String(36), ForeignKey("settlements.id"), nullable=False, index=True)
    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)

    commission_no = Column(String(50), unique=True, nullable=False, index=True)

    commission_type = Column(String(30), nullable=False)
    amount = Column(Float, default=0.0)
    rate = Column(Float, default=0.0)

    base_amount = Column(Float, default=0.0)

    status = Column(String(20), default="pending", index=True)

    distributed_at = Column(DateTime, nullable=True)
    transaction_id = Column(String(100))

    remark = Column(String(500))

    settlement = relationship("Settlement", back_populates="commissions")
    engineer = relationship("Engineer")
