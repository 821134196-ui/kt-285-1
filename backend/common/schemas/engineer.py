from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator


class SkillTagBase(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=50)
    skill_code: str = Field(..., min_length=1, max_length=50)
    skill_level: str = Field("intermediate", max_length=20)
    certification_no: Optional[str] = None
    expired_at: Optional[datetime] = None


class SkillTagCreate(SkillTagBase):
    pass


class SkillTagResponse(SkillTagBase):
    id: str
    engineer_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class ServiceAreaBase(BaseModel):
    province: Optional[str] = None
    city: str = Field(..., min_length=1, max_length=50)
    district: str = Field(..., min_length=1, max_length=50)
    priority: int = Field(1, ge=1)


class ServiceAreaCreate(ServiceAreaBase):
    pass


class ServiceAreaResponse(ServiceAreaBase):
    id: str
    engineer_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class EngineerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20)
    id_card: Optional[str] = None
    gender: Optional[str] = None
    age: Optional[int] = None
    avatar_url: Optional[str] = None
    id_card_front: Optional[str] = None
    id_card_back: Optional[str] = None
    certificate_url: Optional[str] = None
    work_years: int = 0
    introduction: Optional[str] = None
    daily_order_limit: int = Field(8, ge=1, le=20)
    status: str = Field("available", max_length=20)


class EngineerCreate(EngineerBase):
    skill_tags: List[SkillTagCreate] = []
    service_areas: List[ServiceAreaCreate] = []

    @field_validator("id_card")
    @classmethod
    def validate_id_card(cls, v: Optional[str]) -> Optional[str]:
        if v and len(v) not in [15, 18]:
            raise ValueError("身份证号长度不正确")
        return v


class EngineerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone: Optional[str] = Field(None, min_length=7, max_length=20)
    avatar_url: Optional[str] = None
    introduction: Optional[str] = None
    work_years: Optional[int] = None
    daily_order_limit: Optional[int] = Field(None, ge=1, le=20)
    status: Optional[str] = None
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    online_status: Optional[str] = None


class EngineerResponse(EngineerBase):
    id: str
    current_latitude: float = 0.0
    current_longitude: float = 0.0
    last_location_update: Optional[datetime] = None
    rating: float = 5.0
    total_orders: int = 0
    completed_orders: int = 0
    current_load: int = 0
    online_status: str = "offline"
    balance: float = 0.0
    frozen_balance: float = 0.0
    is_verified: bool = False
    verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    skill_tags: List[SkillTagResponse] = []
    service_areas: List[ServiceAreaResponse] = []

    class Config:
        from_attributes = True


class EngineerListResponse(BaseModel):
    items: List[EngineerResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
