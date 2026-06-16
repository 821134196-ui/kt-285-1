from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import Engineer, SkillTag, ServiceArea
from common.schemas import (
    EngineerCreate, EngineerUpdate,
    SkillTagCreate,
    ServiceAreaCreate,
    PageParams,
)
from common.exceptions import EngineerNotFoundException


class EngineerService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, data: EngineerCreate) -> Engineer:
        engineer_data = data.model_dump(exclude={"skill_tags", "service_areas"})
        engineer = Engineer(**engineer_data)

        self.db.add(engineer)
        self.db.flush()

        for tag_data in data.skill_tags:
            tag = SkillTag(engineer_id=engineer.id, **tag_data.model_dump())
            self.db.add(tag)

        for area_data in data.service_areas:
            area = ServiceArea(engineer_id=engineer.id, **area_data.model_dump())
            self.db.add(area)

        self.db.commit()
        self.db.refresh(engineer)
        return engineer

    def update(self, engineer_id: str, data: EngineerUpdate) -> Engineer:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        update_data = data.model_dump(exclude_unset=True)

        if "current_latitude" in update_data or "current_longitude" in update_data:
            update_data["last_location_update"] = datetime.utcnow()

        for key, value in update_data.items():
            setattr(engineer, key, value)

        self.db.commit()
        self.db.refresh(engineer)
        return engineer

    def get_by_id(self, engineer_id: str) -> Optional[Engineer]:
        return self.db.query(Engineer).filter(
            Engineer.id == engineer_id,
            Engineer.is_deleted == False
        ).first()

    def get_by_phone(self, phone: str) -> Optional[Engineer]:
        return self.db.query(Engineer).filter(
            Engineer.phone == phone,
            Engineer.is_deleted == False
        ).first()

    def list(
        self,
        page_params: PageParams,
        status: Optional[str] = None,
        city: Optional[str] = None,
        skill_code: Optional[str] = None,
    ) -> Tuple[List[Engineer], int]:
        query = self.db.query(Engineer).filter(Engineer.is_deleted == False)

        if status:
            query = query.filter(Engineer.status == status)
        if city:
            query = query.join(ServiceArea).filter(ServiceArea.city == city)
        if skill_code:
            query = query.join(SkillTag).filter(SkillTag.skill_code == skill_code)
        if page_params.keyword:
            query = query.filter(
                (Engineer.name.contains(page_params.keyword)) |
                (Engineer.phone.contains(page_params.keyword))
            )

        total = query.count()
        items = query.order_by(Engineer.rating.desc(), Engineer.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def list_available(
        self,
        city: Optional[str] = None,
        district: Optional[str] = None,
        required_skill_codes: Optional[List[str]] = None,
    ) -> List[Engineer]:
        query = self.db.query(Engineer).filter(
            Engineer.is_deleted == False,
            Engineer.status == "available",
            Engineer.online_status == "online",
            Engineer.current_load < Engineer.daily_order_limit,
        )

        if city or district:
            query = query.join(ServiceArea)
            if city:
                query = query.filter(ServiceArea.city == city)
            if district:
                query = query.filter(ServiceArea.district == district)

        if required_skill_codes:
            query = query.join(SkillTag).filter(
                SkillTag.skill_code.in_(required_skill_codes)
            )

        return query.order_by(Engineer.rating.desc()).all()

    def add_skill(self, engineer_id: str, tag_data: SkillTagCreate) -> SkillTag:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        tag = SkillTag(engineer_id=engineer_id, **tag_data.model_dump())
        self.db.add(tag)
        self.db.commit()
        self.db.refresh(tag)
        return tag

    def remove_skill(self, skill_tag_id: str) -> None:
        tag = self.db.query(SkillTag).filter(
            SkillTag.id == skill_tag_id,
            SkillTag.is_deleted == False
        ).first()
        if tag:
            tag.is_deleted = True
            self.db.commit()

    def add_service_area(self, engineer_id: str, area_data: ServiceAreaCreate) -> ServiceArea:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        area = ServiceArea(engineer_id=engineer_id, **area_data.model_dump())
        self.db.add(area)
        self.db.commit()
        self.db.refresh(area)
        return area

    def remove_service_area(self, area_id: str) -> None:
        area = self.db.query(ServiceArea).filter(
            ServiceArea.id == area_id,
            ServiceArea.is_deleted == False
        ).first()
        if area:
            area.is_deleted = True
            self.db.commit()

    def update_location(
        self,
        engineer_id: str,
        latitude: float,
        longitude: float,
    ) -> Engineer:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        engineer.current_latitude = latitude
        engineer.current_longitude = longitude
        engineer.last_location_update = datetime.utcnow()

        self.db.commit()
        self.db.refresh(engineer)
        return engineer

    def update_rating(self, engineer_id: str, rating: float) -> Engineer:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        engineer.total_orders += 1
        engineer.completed_orders += 1
        engineer.total_score += rating
        engineer.rating = engineer.total_score / engineer.total_orders

        self.db.commit()
        self.db.refresh(engineer)
        return engineer

    def update_load(self, engineer_id: str, delta: int) -> Engineer:
        engineer = self.get_by_id(engineer_id)
        if not engineer:
            raise EngineerNotFoundException(engineer_id)

        engineer.current_load = max(0, engineer.current_load + delta)
        self.db.commit()
        self.db.refresh(engineer)
        return engineer

    def delete(self, engineer_id: str) -> None:
        engineer = self.get_by_id(engineer_id)
        if engineer:
            engineer.is_deleted = True
            self.db.commit()

    def get_skill_codes(self, engineer_id: str) -> List[str]:
        tags = self.db.query(SkillTag).filter(
            SkillTag.engineer_id == engineer_id,
            SkillTag.is_deleted == False
        ).all()
        return [tag.skill_code for tag in tags]

    def get_service_areas(self, engineer_id: str) -> List[Tuple[str, str]]:
        areas = self.db.query(ServiceArea).filter(
            ServiceArea.engineer_id == engineer_id,
            ServiceArea.is_deleted == False
        ).all()
        return [(area.city, area.district) for area in areas]
