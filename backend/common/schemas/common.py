from datetime import datetime
from typing import Generic, TypeVar, Optional, List
from pydantic import BaseModel, Field, field_validator


T = TypeVar("T")


class PageParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    keyword: Optional[str] = None

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


class PageResult(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "success"
    data: Optional[T] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class IdempotentRequest(BaseModel):
    request_id: str = Field(..., description="幂等请求ID，确保同一请求只处理一次")

    @field_validator("request_id")
    @classmethod
    def request_id_not_empty(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError("request_id不能为空")
        return v
