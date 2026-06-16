from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import Order, OrderImage, ServiceCategory
from common.schemas import (
    OrderCreate, OrderUpdate,
    ServiceCategoryCreate, ServiceCategoryUpdate,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    OrderStatusInvalidException,
    IdempotentViolationException,
)
from common.utils import generate_order_no, generate_idempotent_key
from .states import OrderStatus, can_transition, VALID_CANCEL_STATUS


class ServiceCategoryService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, data: ServiceCategoryCreate) -> ServiceCategory:
        category = ServiceCategory(**data.model_dump())
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def update(self, category_id: str, data: ServiceCategoryUpdate) -> ServiceCategory:
        category = self.db.query(ServiceCategory).filter(
            ServiceCategory.id == category_id,
            ServiceCategory.is_deleted == False
        ).first()
        if not category:
            raise OrderNotFoundException(category_id)

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(category, key, value)

        self.db.commit()
        self.db.refresh(category)
        return category

    def get_by_id(self, category_id: str) -> Optional[ServiceCategory]:
        return self.db.query(ServiceCategory).filter(
            ServiceCategory.id == category_id,
            ServiceCategory.is_deleted == False
        ).first()

    def list(self, page_params: PageParams) -> Tuple[List[ServiceCategory], int]:
        query = self.db.query(ServiceCategory).filter(ServiceCategory.is_deleted == False)

        if page_params.keyword:
            query = query.filter(
                (ServiceCategory.name.contains(page_params.keyword)) |
                (ServiceCategory.code.contains(page_params.keyword))
            )

        total = query.count()
        items = query.order_by(ServiceCategory.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def delete(self, category_id: str) -> None:
        category = self.get_by_id(category_id)
        if category:
            category.is_deleted = True
            self.db.commit()


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, data: OrderCreate, request_id: str) -> Order:
        idempotent_key = generate_idempotent_key("order_create", request_id)
        existing = self.db.query(Order).filter(
            Order.order_no == idempotent_key[:20]
        ).first()
        if existing:
            raise IdempotentViolationException(request_id)

        order_data = data.model_dump(exclude={"images"})
        order_no = generate_order_no()

        order = Order(
            **order_data,
            order_no=order_no,
            status=OrderStatus.PENDING,
            payment_status="unpaid",
        )

        self.db.add(order)
        self.db.flush()

        for img_data in data.images:
            image = OrderImage(
                order_id=order.id,
                **img_data.model_dump()
            )
            self.db.add(image)

        self.db.commit()
        self.db.refresh(order)
        return order

    def update(self, order_id: str, data: OrderUpdate) -> Order:
        order = self.get_by_id(order_id)
        if not order:
            raise OrderNotFoundException(order_id)

        if order.status not in [OrderStatus.PENDING, OrderStatus.DISPATCHING]:
            raise OrderStatusInvalidException(order.status, "pending/dispatching")

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(order, key, value)

        self.db.commit()
        self.db.refresh(order)
        return order

    def get_by_id(self, order_id: str) -> Optional[Order]:
        return self.db.query(Order).filter(
            Order.id == order_id,
            Order.is_deleted == False
        ).first()

    def get_by_no(self, order_no: str) -> Optional[Order]:
        return self.db.query(Order).filter(
            Order.order_no == order_no,
            Order.is_deleted == False
        ).first()

    def list(
        self,
        page_params: PageParams,
        status: Optional[str] = None,
        engineer_id: Optional[str] = None,
        customer_phone: Optional[str] = None,
    ) -> Tuple[List[Order], int]:
        query = self.db.query(Order).filter(Order.is_deleted == False)

        if status:
            query = query.filter(Order.status == status)
        if engineer_id:
            query = query.filter(Order.engineer_id == engineer_id)
        if customer_phone:
            query = query.filter(Order.customer_phone == customer_phone)
        if page_params.keyword:
            query = query.filter(
                (Order.order_no.contains(page_params.keyword)) |
                (Order.customer_name.contains(page_params.keyword)) |
                (Order.address_detail.contains(page_params.keyword))
            )

        total = query.count()
        items = query.order_by(Order.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def update_status(self, order_id: str, target_status: str) -> Order:
        order = self.get_by_id(order_id)
        if not order:
            raise OrderNotFoundException(order_id)

        if not can_transition(order.status, target_status):
            raise OrderStatusInvalidException(order.status, target_status)

        order.status = target_status
        self.db.commit()
        self.db.refresh(order)
        return order

    def cancel(self, order_id: str, cancel_reason: str, operator: str) -> Order:
        order = self.get_by_id(order_id)
        if not order:
            raise OrderNotFoundException(order_id)

        if order.status not in VALID_CANCEL_STATUS:
            raise OrderStatusInvalidException(order.status, "可取消状态")

        order.status = OrderStatus.CANCELLED
        order.cancel_reason = cancel_reason
        order.cancelled_at = datetime.utcnow()
        order.cancelled_by = operator

        self.db.commit()
        self.db.refresh(order)
        return order

    def assign_engineer(self, order_id: str, engineer_id: str) -> Order:
        order = self.get_by_id(order_id)
        if not order:
            raise OrderNotFoundException(order_id)

        order.engineer_id = engineer_id
        order.dispatch_time = datetime.utcnow()
        order.status = OrderStatus.DISPATCHED

        self.db.commit()
        self.db.refresh(order)
        return order
