from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from common.database import get_db
from common.schemas import (
    ApiResponse, PageParams,
    EngineerCreate, EngineerUpdate, EngineerResponse,
    SkillTagCreate, SkillTagResponse,
    ServiceAreaCreate, ServiceAreaResponse,
)
from modules.engineer import EngineerService

router = APIRouter(prefix="/api/v1/engineers", tags=["工程师管理"])


@router.post("", response_model=ApiResponse[EngineerResponse])
def create_engineer(
    data: EngineerCreate,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    engineer = service.create(data)
    return ApiResponse(data=engineer)


@router.get("", response_model=ApiResponse)
def list_engineers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = None,
    status: str = None,
    city: str = None,
    skill_code: str = None,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    page_params = PageParams(page=page, page_size=page_size, keyword=keyword)
    items, total = service.list(page_params, status, city, skill_code)
    return ApiResponse(data={
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/available", response_model=ApiResponse[list[EngineerResponse]])
def list_available_engineers(
    city: str = None,
    district: str = None,
    skill_codes: str = None,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    skill_list = skill_codes.split(",") if skill_codes else None
    engineers = service.list_available(city, district, skill_list)
    return ApiResponse(data=engineers)


@router.get("/{engineer_id}", response_model=ApiResponse[EngineerResponse])
def get_engineer(
    engineer_id: str,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    engineer = service.get_by_id(engineer_id)
    return ApiResponse(data=engineer)


@router.put("/{engineer_id}", response_model=ApiResponse[EngineerResponse])
def update_engineer(
    engineer_id: str,
    data: EngineerUpdate,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    engineer = service.update(engineer_id, data)
    return ApiResponse(data=engineer)


@router.post("/{engineer_id}/location", response_model=ApiResponse[EngineerResponse])
def update_location(
    engineer_id: str,
    latitude: float,
    longitude: float,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    engineer = service.update_location(engineer_id, latitude, longitude)
    return ApiResponse(data=engineer)


@router.post("/{engineer_id}/skills", response_model=ApiResponse[SkillTagResponse])
def add_skill(
    engineer_id: str,
    data: SkillTagCreate,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    tag = service.add_skill(engineer_id, data)
    return ApiResponse(data=tag)


@router.delete("/{engineer_id}/skills/{skill_id}", response_model=ApiResponse)
def remove_skill(
    engineer_id: str,
    skill_id: str,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    service.remove_skill(skill_id)
    return ApiResponse(message="删除成功")


@router.post("/{engineer_id}/areas", response_model=ApiResponse[ServiceAreaResponse])
def add_service_area(
    engineer_id: str,
    data: ServiceAreaCreate,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    area = service.add_service_area(engineer_id, data)
    return ApiResponse(data=area)


@router.delete("/{engineer_id}/areas/{area_id}", response_model=ApiResponse)
def remove_service_area(
    engineer_id: str,
    area_id: str,
    db: Session = Depends(get_db),
):
    service = EngineerService(db)
    service.remove_service_area(area_id)
    return ApiResponse(message="删除成功")
