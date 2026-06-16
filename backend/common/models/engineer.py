from sqlalchemy import Column, String, Integer, Float, ForeignKey, Text, Boolean, DateTime
from sqlalchemy.orm import relationship

from .base import BaseModel


class Engineer(BaseModel):
    __tablename__ = "engineers"

    name = Column(String(100), nullable=False)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    id_card = Column(String(18), unique=True, nullable=True)

    gender = Column(String(10))
    age = Column(Integer)

    avatar_url = Column(String(255))
    id_card_front = Column(String(255))
    id_card_back = Column(String(255))
    certificate_url = Column(String(255))

    work_years = Column(Integer, default=0)
    introduction = Column(Text)

    current_latitude = Column(Float, default=0.0)
    current_longitude = Column(Float, default=0.0)
    last_location_update = Column(DateTime)

    rating = Column(Float, default=5.0, index=True)
    total_orders = Column(Integer, default=0)
    completed_orders = Column(Integer, default=0)
    total_score = Column(Float, default=0.0)

    daily_order_limit = Column(Integer, default=8)
    current_load = Column(Integer, default=0)

    status = Column(String(20), default="available", index=True)
    online_status = Column(String(20), default="offline")

    balance = Column(Float, default=0.0)
    frozen_balance = Column(Float, default=0.0)

    is_verified = Column(Boolean, default=False)
    verified_at = Column(DateTime)

    skill_tags = relationship("SkillTag", back_populates="engineer")
    service_areas = relationship("ServiceArea", back_populates="engineer")
    orders = relationship("Order", back_populates="engineer")
    dispatched_records = relationship("DispatchRecord", back_populates="engineer")
    checkin_records = relationship("CheckInRecord", back_populates="engineer")


class SkillTag(BaseModel):
    __tablename__ = "skill_tags"

    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)
    skill_name = Column(String(50), nullable=False)
    skill_code = Column(String(50), nullable=False)
    skill_level = Column(String(20), default="intermediate")
    certification_no = Column(String(100))
    expired_at = Column(DateTime)

    engineer = relationship("Engineer", back_populates="skill_tags")


class ServiceArea(BaseModel):
    __tablename__ = "service_areas"

    engineer_id = Column(String(36), ForeignKey("engineers.id"), nullable=False, index=True)
    province = Column(String(50))
    city = Column(String(50), nullable=False)
    district = Column(String(50), nullable=False)
    priority = Column(Integer, default=1)

    engineer = relationship("Engineer", back_populates="service_areas")
