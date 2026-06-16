from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, Text, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel


class FulfillmentRecord(BaseModel):
    __tablename__ = "fulfillment_records"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, unique=True, index=True)
    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)

    status = Column(String(30), default="pending", index=True)

    departed_at = Column(DateTime)
    arrived_at = Column(DateTime)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)

    actual_work_hours = Column(Float, default=0.0)
    fault_found = Column(Text)
    solution_description = Column(Text)

    needs_spare_parts = Column(Boolean, default=False)
    additional_quote_amount = Column(Float, default=0.0)
    quote_approved = Column(Boolean, default=False)
    quote_approved_at = Column(DateTime)
    quote_approved_by = Column(String(36))

    customer_remark = Column(Text)
    rating = Column(Float, default=5.0)
    review_content = Column(Text)
    reviewed_at = Column(DateTime)

    order = relationship("Order", back_populates="fulfillment")
    checkin_records = relationship("CheckInRecord", back_populates="fulfillment")
    spare_usages = relationship("SpareUsage", back_populates="fulfillment")
    signature = relationship("CustomerSignature", back_populates="fulfillment", uselist=False)


class CheckInRecord(BaseModel):
    __tablename__ = "checkin_records"

    fulfillment_id = Column(String(36), ForeignKey("fulfillment_records.id"), nullable=False, index=True)
    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)

    checkin_type = Column(String(20), nullable=False)
    checkin_time = Column(DateTime, nullable=False)

    latitude = Column(Float)
    longitude = Column(Float)
    location_accuracy = Column(Float)

    photo_url = Column(String(255))
    remark = Column(String(500))

    fulfillment = relationship("FulfillmentRecord", back_populates="checkin_records")
    engineer = relationship("Engineer", back_populates="checkin_records")


class SpareUsage(BaseModel):
    __tablename__ = "spare_usages"

    fulfillment_id = Column(String(36), ForeignKey("fulfillment_records.id"), nullable=False, index=True)
    spare_part_id = Column(String(36), ForeignKey("spare_parts.id"), nullable=False, index=True)

    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    total_amount = Column(Float, default=0.0)

    usage_type = Column(String(20), default="replacement")
    is_returned = Column(Boolean, default=False)
    returned_quantity = Column(Integer, default=0)
    returned_at = Column(DateTime)

    stock_transaction_id = Column(String(36), ForeignKey("stock_transactions.id"))

    fulfillment = relationship("FulfillmentRecord", back_populates="spare_usages")
    spare_part = relationship("SparePart")
    stock_transaction = relationship("StockTransaction")


class CustomerSignature(BaseModel):
    __tablename__ = "customer_signatures"

    fulfillment_id = Column(String(36), ForeignKey("fulfillment_records.id"), nullable=False, unique=True, index=True)

    signer_name = Column(String(100), nullable=False)
    signer_phone = Column(String(20), nullable=False)
    signature_url = Column(String(255), nullable=False)
    signed_at = Column(DateTime, nullable=False)

    confirmed_items = Column(Text)
    total_amount = Column(Float, default=0.0)

    fulfillment = relationship("FulfillmentRecord", back_populates="signature")
