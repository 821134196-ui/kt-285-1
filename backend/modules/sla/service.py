from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import Order, SLARecord, ReassignmentRecord, Engineer
from common.schemas import (
    ReassignmentRequest, ReassignmentCancelRequest,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    EngineerNotFoundException,
    DispatchConflictException,
    IdempotentViolationException,
    OrderStatusInvalidException,
)
from common.config import settings
from common.utils import generate_idempotent_key, generate_serial_no
from modules.order.service import OrderService
from modules.order.states import OrderStatus
from modules.engineer.service import EngineerService


class SLAService:
    def __init__(self, db: Session):
        self.db = db
        self.order_service = OrderService(db)

    def create_sla(self, order_id: str, sla_type: str, sla_name: str, threshold_minutes: int) -> SLARecord:
        order = self.order_service.get_by_id(order_id)
        if not order:
            raise OrderNotFoundException(order_id)

        expected_time = datetime.utcnow() + timedelta(minutes=threshold_minutes)

        sla = SLARecord(
            order_id=order_id,
            sla_type=sla_type,
            sla_name=sla_name,
            expected_time=expected_time,
            threshold_minutes=threshold_minutes,
            is_violated=False,
            escalation_level=0,
        )
        self.db.add(sla)
        self.db.commit()
        self.db.refresh(sla)
        return sla

    def check_sla_violations(self) -> List[SLARecord]:
        now = datetime.utcnow()
        violated_slas = self.db.query(SLARecord).filter(
            SLARecord.is_violated == False,
            SLARecord.is_deleted == False,
            SLARecord.expected_time <= now,
        ).all()

        for sla in violated_slas:
            sla.is_violated = True
            sla.actual_time = now
            sla.actual_minutes = int((now - sla.expected_time).total_seconds() / 60) + sla.threshold_minutes

            if sla.actual_minutes > sla.threshold_minutes * 2:
                sla.violation_level = "critical"
                sla.escalation_level = 3
            elif sla.actual_minutes > sla.threshold_minutes * 1.5:
                sla.violation_level = "serious"
                sla.escalation_level = 2
            else:
                sla.violation_level = "warning"
                sla.escalation_level = 1

            self._handle_sla_violation(sla)

        self.db.commit()
        return violated_slas

    def _handle_sla_violation(self, sla: SLARecord) -> None:
        if sla.sla_type == "accept" and sla.escalation_level >= 2:
            order = self.order_service.get_by_id(sla.order_id)
            if order and order.status in [OrderStatus.DISPATCHED, OrderStatus.DISPATCHING]:
                order.status = OrderStatus.REASSIGNING

    def complete_sla(self, sla_id: str, operator: Optional[str] = None) -> SLARecord:
        sla = self.db.query(SLARecord).filter(
            SLARecord.id == sla_id,
            SLARecord.is_deleted == False
        ).first()
        if not sla:
            raise OrderNotFoundException(sla_id)

        now = datetime.utcnow()
        sla.actual_time = now
        actual_minutes = int((now - (sla.expected_time - timedelta(minutes=sla.threshold_minutes))).total_seconds() / 60)
        sla.actual_minutes = actual_minutes

        if not sla.is_violated:
            sla.is_violated = actual_minutes > sla.threshold_minutes
            if sla.is_violated:
                if actual_minutes > sla.threshold_minutes * 2:
                    sla.violation_level = "critical"
                    sla.escalation_level = 3
                elif actual_minutes > sla.threshold_minutes * 1.5:
                    sla.violation_level = "serious"
                    sla.escalation_level = 2
                else:
                    sla.violation_level = "warning"
                    sla.escalation_level = 1

        sla.handled_at = now
        sla.handled_by = operator
        sla.handle_result = f"SLA已完成，实际用时 {actual_minutes} 分钟"

        self.db.commit()
        self.db.refresh(sla)
        return sla

    def list(
        self,
        page_params: PageParams,
        order_id: Optional[str] = None,
        is_violated: Optional[bool] = None,
        escalation_level: Optional[int] = None,
    ) -> Tuple[List[SLARecord], int]:
        query = self.db.query(SLARecord).filter(SLARecord.is_deleted == False)

        if order_id:
            query = query.filter(SLARecord.order_id == order_id)
        if is_violated is not None:
            query = query.filter(SLARecord.is_violated == is_violated)
        if escalation_level is not None:
            query = query.filter(SLARecord.escalation_level == escalation_level)

        total = query.count()
        items = query.order_by(SLARecord.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total


class ReassignmentService:
    def __init__(self, db: Session):
        self.db = db
        self.order_service = OrderService(db)
        self.engineer_service = EngineerService(db)

    def request_reassignment(self, request: ReassignmentRequest) -> ReassignmentRecord:
        order = self.order_service.get_by_id(request.order_id)
        if not order:
            raise OrderNotFoundException(request.order_id)

        to_engineer = self.engineer_service.get_by_id(request.to_engineer_id)
        if not to_engineer:
            raise EngineerNotFoundException(request.to_engineer_id)

        idempotent_key = generate_idempotent_key(
            "reassignment", request.request_id,
            request.order_id, request.to_engineer_id
        )

        existing = self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.idempotent_key == idempotent_key,
            ReassignmentRecord.is_deleted == False
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        pending_reassignment = self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.order_id == request.order_id,
            ReassignmentRecord.status == "pending",
            ReassignmentRecord.is_deleted == False
        ).first()
        if pending_reassignment:
            raise DispatchConflictException(
                request.order_id,
                "该订单已有待处理的改派申请"
            )

        current_engineer_id = order.engineer_id
        previous_status = order.status

        valid_for_reassign = {
            OrderStatus.DISPATCHED,
            OrderStatus.ACCEPTED,
            OrderStatus.DEPARTED,
            OrderStatus.ARRIVED,
            OrderStatus.WORKING,
        }
        if previous_status not in valid_for_reassign:
            raise OrderStatusInvalidException(previous_status, "可改派状态")

        max_sequence = self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.order_id == request.order_id,
            ReassignmentRecord.is_deleted == False
        ).count()

        reassignment = ReassignmentRecord(
            order_id=request.order_id,
            idempotent_key=idempotent_key,
            from_engineer_id=current_engineer_id,
            to_engineer_id=request.to_engineer_id,
            reason=request.reason,
            reason_detail=request.reason_detail,
            status="pending",
            previous_order_status=previous_status,
            new_order_status=OrderStatus.REASSIGNING,
            initiated_by=request.initiated_by,
            initiated_at=datetime.utcnow(),
            operation_sequence=max_sequence + 1,
        )
        self.db.add(reassignment)

        order.status = OrderStatus.REASSIGNING

        self.db.commit()
        self.db.refresh(reassignment)
        return reassignment

    def process_reassignment(self, reassignment_id: str, operator: str, approve: bool) -> ReassignmentRecord:
        reassignment = self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.id == reassignment_id,
            ReassignmentRecord.is_deleted == False
        ).first()
        if not reassignment:
            raise OrderNotFoundException(reassignment_id)

        if reassignment.status != "pending":
            raise DispatchConflictException(
                reassignment_id,
                f"改派状态 {reassignment.status} 不允许处理"
            )

        order = self.order_service.get_by_id(reassignment.order_id)
        if not order:
            raise OrderNotFoundException(reassignment.order_id)

        if approve:
            if reassignment.from_engineer_id:
                self.engineer_service.update_load(reassignment.from_engineer_id, -1)

            self.engineer_service.update_load(reassignment.to_engineer_id, 1)

            order.engineer_id = reassignment.to_engineer_id
            order.status = OrderStatus.DISPATCHED
            order.dispatch_time = datetime.utcnow()

            reassignment.status = "approved"
            reassignment.new_order_status = OrderStatus.DISPATCHED
        else:
            order.status = reassignment.previous_order_status
            reassignment.status = "rejected"
            reassignment.new_order_status = reassignment.previous_order_status

        reassignment.processed_at = datetime.utcnow()
        reassignment.processed_by = operator

        self.db.commit()
        self.db.refresh(reassignment)
        return reassignment

    def cancel_reassignment(self, request: ReassignmentCancelRequest) -> ReassignmentRecord:
        reassignment = self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.id == request.reassignment_id,
            ReassignmentRecord.is_deleted == False
        ).first()
        if not reassignment:
            raise OrderNotFoundException(request.reassignment_id)

        if reassignment.status != "pending":
            raise DispatchConflictException(
                request.reassignment_id,
                f"改派状态 {reassignment.status} 不允许取消"
            )

        order = self.order_service.get_by_id(reassignment.order_id)
        if order:
            order.status = reassignment.previous_order_status

        reassignment.status = "cancelled"
        reassignment.processed_at = datetime.utcnow()
        reassignment.processed_by = request.operator
        reassignment.reason_detail = (reassignment.reason_detail or "") + f" [取消原因: {request.cancel_reason}]"

        self.db.commit()
        self.db.refresh(reassignment)
        return reassignment

    def list(
        self,
        page_params: PageParams,
        order_id: Optional[str] = None,
        from_engineer_id: Optional[str] = None,
        to_engineer_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Tuple[List[ReassignmentRecord], int]:
        query = self.db.query(ReassignmentRecord).filter(ReassignmentRecord.is_deleted == False)

        if order_id:
            query = query.filter(ReassignmentRecord.order_id == order_id)
        if from_engineer_id:
            query = query.filter(ReassignmentRecord.from_engineer_id == from_engineer_id)
        if to_engineer_id:
            query = query.filter(ReassignmentRecord.to_engineer_id == to_engineer_id)
        if status:
            query = query.filter(ReassignmentRecord.status == status)

        total = query.count()
        items = query.order_by(ReassignmentRecord.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def get_by_id(self, reassignment_id: str) -> Optional[ReassignmentRecord]:
        return self.db.query(ReassignmentRecord).filter(
            ReassignmentRecord.id == reassignment_id,
            ReassignmentRecord.is_deleted == False
        ).first()
