from sqlalchemy import Column, String, Integer, DateTime, Float, ForeignKey, Text
from sqlalchemy.orm import relationship

from .base import BaseModel


class ServiceCategory(BaseModel):
    __tablename__ = "service_categories"

    name = Column(String(100), nullable=False, index=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(Text)
    base_price = Column(Float, default=0.0)
    parent_id = Column(String(36), ForeignKey("service_categories.id"), nullable=True)
    required_skills = Column(String(500))

    parent = relationship("ServiceCategory", remote_side="ServiceCategory.id")


class Order(BaseModel):
    __tablename__ = "orders"

    order_no = Column(String(50), unique=True, nullable=False, index=True)
    category_id = Column(String(36), ForeignKey("service_categories.id"), nullable=False)

    customer_name = Column(String(100), nullable=False)
    customer_phone = Column(String(20), nullable=False, index=True)

    address_province = Column(String(50))
    address_city = Column(String(50))
    address_district = Column(String(50))
    address_detail = Column(String(200), nullable=False)
    address_latitude = Column(Float)
    address_longitude = Column(Float)

    expected_start_time = Column(DateTime, nullable=False)
    expected_end_time = Column(DateTime, nullable=False)

    fault_description = Column(Text)
    fault_level = Column(String(20), default="normal")

    status = Column(String(30), default="pending", index=True)

    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=True)

    dispatch_mode = Column(String(20), default="auto")
    dispatch_time = Column(DateTime, nullable=True)

    estimated_amount = Column(Float, default=0.0)
    actual_amount = Column(Float, default=0.0)
    deposit_amount = Column(Float, default=0.0)

    payment_status = Column(String(20), default="unpaid")
    payment_time = Column(DateTime, nullable=True)

    remark = Column(Text)
    cancel_reason = Column(Text)
    cancelled_at = Column(DateTime, nullable=True)
    cancelled_by = Column(String(36), nullable=True)

    source = Column(String(30), default="app")

    category = relationship("ServiceCategory")
    images = relationship("OrderImage", back_populates="order")
    engineer = relationship("Engineer")
    fulfillment = relationship("FulfillmentRecord", back_populates="order", uselist=False)
    dispatches = relationship("DispatchRecord", back_populates="order")
    sla_records = relationship("SLARecord", back_populates="order")
    reassignments = relationship("ReassignmentRecord", back_populates="order")
    settlement = relationship("Settlement", back_populates="order", uselist=False)


class OrderImage(BaseModel):
    __tablename__ = "order_images"

    order_id = Column(String(36), ForeignKey("orders.id"), nullable=False, index=True)
    image_url = Column(String(255), nullable=False)
    image_type = Column(String(20), default="fault")
    sort_order = Column(Integer, default=0)

    order = relationship("Order", back_populates="images")
