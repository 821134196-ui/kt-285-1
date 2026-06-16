import json
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import Order, Engineer, DispatchRecord, DispatchScore
from common.schemas import (
    DispatchRequest, DispatchAcceptRequest, DispatchRejectRequest, GrabOrderRequest,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    EngineerNotFoundException,
    DispatchConflictException,
    IdempotentViolationException,
)
from common.config import settings
from common.utils import generate_idempotent_key
from modules.order.service import OrderService
from modules.order.states import OrderStatus
from modules.engineer.service import EngineerService
from .scoring_engine import DispatchScoringEngine, ScoreResult


class DispatchService:
    def __init__(self, db: Session):
        self.db = db
        self.scoring_engine = DispatchScoringEngine()
        self.order_service = OrderService(db)
        self.engineer_service = EngineerService(db)

    def auto_dispatch(self, request: DispatchRequest) -> List[DispatchRecord]:
        idempotent_key = generate_idempotent_key("auto_dispatch", request.request_id, request.order_id)
        existing = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        order = self.order_service.get_by_id(request.order_id)
        if not order:
            raise OrderNotFoundException(request.order_id)

        if order.status not in [OrderStatus.PENDING, OrderStatus.DISPATCHING]:
            raise DispatchConflictException(
                request.order_id,
                f"订单状态 {order.status} 不允许派单"
            )

        required_skills = []
        if order.category and order.category.required_skills:
            required_skills = [s.strip() for s in order.category.required_skills.split(",") if s.strip()]

        available_engineers = self.engineer_service.list_available(
            city=order.address_city,
            district=order.address_district,
            required_skill_codes=required_skills if required_skills else None,
        )

        if not available_engineers:
            raise DispatchConflictException(request.order_id, "暂无可用工程师")

        all_engineers = available_engineers

        score_results: List[ScoreResult] = []
        for engineer in available_engineers:
            engineer_orders = self.db.query(Order).filter(
                Order.engineer_id == engineer.id,
                Order.status.in_([
                    OrderStatus.ACCEPTED,
                    OrderStatus.DEPARTED,
                    OrderStatus.ARRIVED,
                    OrderStatus.WORKING,
                    OrderStatus.QUOTING,
                ]),
                Order.is_deleted == False
            ).all()

            score_result = self.scoring_engine.score_engineer(
                order=order,
                engineer=engineer,
                all_engineers=all_engineers,
                engineer_service=self.engineer_service,
                engineer_orders=engineer_orders,
            )
            score_results.append(score_result)

        score_results.sort(key=lambda x: x.total_score, reverse=True)
        top_results = score_results[:request.top_n]

        dispatch_records = []
        order.status = OrderStatus.DISPATCHING

        for idx, score_result in enumerate(top_results):
            dispatch = DispatchRecord(
                order_id=order.id,
                engineer_id=score_result.engineer_id,
                dispatch_mode=request.dispatch_mode,
                dispatch_status="pending",
                score=score_result.total_score,
                score_details=json.dumps(score_result.score_details, ensure_ascii=False),
                expired_at=datetime.utcnow() + timedelta(minutes=settings.SLA_ACCEPT_TIMEOUT_MINUTES),
                is_timeout=False,
            )
            self.db.add(dispatch)
            self.db.flush()

            for sort_order, sub_score in enumerate(score_result.sub_dimension_scores):
                score_record = DispatchScore(
                    dispatch_id=dispatch.id,
                    dimension=sub_score.dimension.value,
                    sub_dimension=sub_score.sub_dimension,
                    raw_value=sub_score.raw_value,
                    normalized_value=sub_score.normalized_value,
                    weight=sub_score.weight,
                    weighted_score=sub_score.weighted_score,
                    explanation=sub_score.explanation,
                    sort_order=sort_order,
                )
                self.db.add(score_record)

            dispatch_records.append(dispatch)

        order.status = OrderStatus.DISPATCHED
        order.dispatch_time = datetime.utcnow()
        if dispatch_records:
            order.engineer_id = dispatch_records[0].engineer_id

        self.db.commit()

        for dispatch in dispatch_records:
            self.db.refresh(dispatch)

        return dispatch_records

    def accept(self, request: DispatchAcceptRequest) -> DispatchRecord:
        idempotent_key = generate_idempotent_key("dispatch_accept", request.request_id, request.dispatch_id)
        existing = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        dispatch = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == request.dispatch_id,
            DispatchRecord.is_deleted == False
        ).first()

        if not dispatch:
            raise DispatchConflictException(request.dispatch_id, "派单记录不存在")

        if dispatch.dispatch_status != "pending":
            raise DispatchConflictException(
                request.dispatch_id,
                f"派单状态 {dispatch.dispatch_status} 不允许接单"
            )

        if dispatch.expired_at and dispatch.expired_at < datetime.utcnow():
            dispatch.dispatch_status = "expired"
            dispatch.is_timeout = True
            self.db.commit()
            raise DispatchConflictException(request.dispatch_id, "派单已超时")

        dispatch.dispatch_status = "accepted"
        dispatch.accepted_at = datetime.utcnow()

        order = self.order_service.get_by_id(dispatch.order_id)
        if order:
            order.engineer_id = dispatch.engineer_id
            order.status = OrderStatus.ACCEPTED
            self.engineer_service.update_load(dispatch.engineer_id, 1)

        self._reject_other_dispatches(dispatch.order_id, dispatch.id)

        self.db.commit()
        self.db.refresh(dispatch)
        return dispatch

    def reject(self, request: DispatchRejectRequest) -> DispatchRecord:
        idempotent_key = generate_idempotent_key("dispatch_reject", request.request_id, request.dispatch_id)
        existing = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        dispatch = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == request.dispatch_id,
            DispatchRecord.is_deleted == False
        ).first()

        if not dispatch:
            raise DispatchConflictException(request.dispatch_id, "派单记录不存在")

        if dispatch.dispatch_status != "pending":
            raise DispatchConflictException(
                request.dispatch_id,
                f"派单状态 {dispatch.dispatch_status} 不允许拒单"
            )

        dispatch.dispatch_status = "rejected"
        dispatch.rejected_at = datetime.utcnow()
        dispatch.reject_reason = request.reject_reason

        self.db.commit()
        self.db.refresh(dispatch)

        self._check_all_rejected(dispatch.order_id)

        return dispatch

    def grab_order(self, request: GrabOrderRequest) -> DispatchRecord:
        idempotent_key = generate_idempotent_key("grab_order", request.request_id, request.order_id, request.engineer_id)
        existing = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        order = self.order_service.get_by_id(request.order_id)
        if not order:
            raise OrderNotFoundException(request.order_id)

        if order.dispatch_mode != "grab":
            raise DispatchConflictException(request.order_id, "该订单不支持抢单模式")

        if order.status not in [OrderStatus.PENDING, OrderStatus.DISPATCHING]:
            raise DispatchConflictException(request.order_id, "订单已被接单或取消")

        engineer = self.engineer_service.get_by_id(request.engineer_id)
        if not engineer:
            raise EngineerNotFoundException(request.engineer_id)

        if engineer.current_load >= engineer.daily_order_limit:
            raise DispatchConflictException(request.order_id, "您今日接单已满")

        required_skills = []
        if order.category and order.category.required_skills:
            required_skills = [s.strip() for s in order.category.required_skills.split(",") if s.strip()]

        engineer_skills = self.engineer_service.get_skill_codes(engineer.id)
        if required_skills and not set(required_skills).issubset(set(engineer_skills)):
            raise DispatchConflictException(request.order_id, "您不具备所需技能")

        dispatch = DispatchRecord(
            order_id=order.id,
            engineer_id=engineer.id,
            dispatch_mode="grab",
            dispatch_status="accepted",
            score=0.0,
            accepted_at=datetime.utcnow(),
        )
        self.db.add(dispatch)

        order.engineer_id = engineer.id
        order.status = OrderStatus.ACCEPTED
        order.dispatch_time = datetime.utcnow()

        self.engineer_service.update_load(engineer.id, 1)

        self.db.commit()
        self.db.refresh(dispatch)
        return dispatch

    def list(
        self,
        page_params: PageParams,
        order_id: Optional[str] = None,
        engineer_id: Optional[str] = None,
        dispatch_status: Optional[str] = None,
    ) -> Tuple[List[DispatchRecord], int]:
        query = self.db.query(DispatchRecord).filter(DispatchRecord.is_deleted == False)

        if order_id:
            query = query.filter(DispatchRecord.order_id == order_id)
        if engineer_id:
            query = query.filter(DispatchRecord.engineer_id == engineer_id)
        if dispatch_status:
            query = query.filter(DispatchRecord.dispatch_status == dispatch_status)

        total = query.count()
        items = query.order_by(DispatchRecord.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def get_by_id(self, dispatch_id: str) -> Optional[DispatchRecord]:
        return self.db.query(DispatchRecord).filter(
            DispatchRecord.id == dispatch_id,
            DispatchRecord.is_deleted == False
        ).first()

    def _reject_other_dispatches(self, order_id: str, accepted_dispatch_id: str) -> None:
        pending_dispatches = self.db.query(DispatchRecord).filter(
            DispatchRecord.order_id == order_id,
            DispatchRecord.id != accepted_dispatch_id,
            DispatchRecord.dispatch_status == "pending",
            DispatchRecord.is_deleted == False
        ).all()

        for dispatch in pending_dispatches:
            dispatch.dispatch_status = "rejected"
            dispatch.rejected_at = datetime.utcnow()
            dispatch.reject_reason = "订单已被其他工程师接单"

    def _check_all_rejected(self, order_id: str) -> None:
        pending_dispatches = self.db.query(DispatchRecord).filter(
            DispatchRecord.order_id == order_id,
            DispatchRecord.dispatch_status == "pending",
            DispatchRecord.is_deleted == False
        ).count()

        if pending_dispatches == 0:
            order = self.order_service.get_by_id(order_id)
            if order and order.status == OrderStatus.DISPATCHED:
                order.status = OrderStatus.DISPATCHING
                self.db.commit()
