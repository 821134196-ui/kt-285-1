from datetime import datetime
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from common.models import FulfillmentRecord, CheckInRecord, SpareUsage, CustomerSignature, Order
from common.schemas import (
    CheckInRequest, CheckInResponse,
    SpareUsageRequest,
    AdditionalQuoteRequest, QuoteApproveRequest,
    CustomerSignatureRequest,
    CompleteFulfillmentRequest,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    OrderStatusInvalidException,
    IdempotentViolationException,
)
from common.utils import generate_idempotent_key
from modules.order.service import OrderService
from modules.order.states import OrderStatus
from modules.spares.service import SpareService
from .states import (
    FulfillmentStatus, CheckInType,
    can_transition, CHECKIN_TO_STATUS,
)


class FulfillmentService:
    def __init__(self, db: Session):
        self.db = db
        self.order_service = OrderService(db)
        self.spare_service = SpareService(db)

    def init_fulfillment(self, order_id: str, engineer_id: str) -> FulfillmentRecord:
        existing = self.db.query(FulfillmentRecord).filter(
            FulfillmentRecord.order_id == order_id,
            FulfillmentRecord.is_deleted == False
        ).first()

        if existing:
            return existing

        fulfillment = FulfillmentRecord(
            order_id=order_id,
            engineer_id=engineer_id,
            status=FulfillmentStatus.PENDING,
        )
        self.db.add(fulfillment)
        self.db.commit()
        self.db.refresh(fulfillment)
        return fulfillment

    def check_in(self, request: CheckInRequest) -> CheckInRecord:
        idempotent_key = generate_idempotent_key(
            "checkin", request.request_id,
            request.fulfillment_id, request.checkin_type
        )
        existing = self.db.query(CheckInRecord).filter(
            CheckInRecord.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        target_status = CHECKIN_TO_STATUS.get(request.checkin_type)
        if not target_status:
            raise OrderStatusInvalidException(fulfillment.status, f"无效的打卡类型: {request.checkin_type}")

        if not can_transition(fulfillment.status, target_status):
            raise OrderStatusInvalidException(fulfillment.status, target_status)

        checkin = CheckInRecord(
            fulfillment_id=request.fulfillment_id,
            engineer_id=request.engineer_id,
            checkin_type=request.checkin_type,
            checkin_time=datetime.utcnow(),
            latitude=request.latitude,
            longitude=request.longitude,
            location_accuracy=request.location_accuracy,
            photo_url=request.photo_url,
            remark=request.remark,
        )
        self.db.add(checkin)

        fulfillment.status = target_status
        if request.checkin_type == CheckInType.DEPART:
            fulfillment.departed_at = datetime.utcnow()
        elif request.checkin_type == CheckInType.ARRIVE:
            fulfillment.arrived_at = datetime.utcnow()
        elif request.checkin_type == CheckInType.START:
            fulfillment.started_at = datetime.utcnow()
        elif request.checkin_type == CheckInType.COMPLETE:
            fulfillment.completed_at = datetime.utcnow()

        order = self.order_service.get_by_id(fulfillment.order_id)
        if order:
            if request.checkin_type == CheckInType.DEPART:
                order.status = OrderStatus.DEPARTED
            elif request.checkin_type == CheckInType.ARRIVE:
                order.status = OrderStatus.ARRIVED
            elif request.checkin_type == CheckInType.START:
                order.status = OrderStatus.WORKING
            elif request.checkin_type == CheckInType.COMPLETE:
                order.status = OrderStatus.COMPLETED

        self.db.commit()
        self.db.refresh(checkin)
        return checkin

    def add_spare_usage(self, request: SpareUsageRequest) -> SpareUsage:
        idempotent_key = generate_idempotent_key(
            "spare_usage", request.request_id,
            request.fulfillment_id, request.spare_part_id
        )
        existing = self.db.query(SpareUsage).filter(
            SpareUsage.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        if fulfillment.status not in [FulfillmentStatus.WORKING, FulfillmentStatus.ARRIVED]:
            raise OrderStatusInvalidException(fulfillment.status, "working/arrived")

        stock_txn = self.spare_service.stock_out(
            spare_part_id=request.spare_part_id,
            quantity=request.quantity,
            unit_price=request.unit_price,
            reference_type="fulfillment",
            reference_id=request.fulfillment_id,
            operator_id=request.request_id,
            operator_name="system",
            remark=f"服务单 {request.fulfillment_id} 领用备件",
            request_id=request.request_id,
        )

        total_amount = request.quantity * request.unit_price

        usage = SpareUsage(
            fulfillment_id=request.fulfillment_id,
            spare_part_id=request.spare_part_id,
            quantity=request.quantity,
            unit_price=request.unit_price,
            total_amount=total_amount,
            usage_type=request.usage_type,
            stock_transaction_id=stock_txn.id,
        )
        self.db.add(usage)

        fulfillment.needs_spare_parts = True

        self.db.commit()
        self.db.refresh(usage)
        return usage

    def return_spare(self, spare_usage_id: str, return_quantity: int, operator: str) -> SpareUsage:
        usage = self.db.query(SpareUsage).filter(
            SpareUsage.id == spare_usage_id,
            SpareUsage.is_deleted == False
        ).first()

        if not usage:
            raise OrderNotFoundException(spare_usage_id)

        if usage.is_returned:
            raise OrderStatusInvalidException("returned", "可退状态")

        available_return = usage.quantity - usage.returned_quantity
        if return_quantity > available_return:
            raise OrderStatusInvalidException(
                f"可退数量 {available_return}",
                f"退回数量 {return_quantity}"
            )

        self.spare_service.stock_return(
            spare_part_id=usage.spare_part_id,
            quantity=return_quantity,
            reference_type="return",
            reference_id=spare_usage_id,
            operator_id=operator,
            operator_name=operator,
            remark=f"服务单 {usage.fulfillment_id} 退回备件",
            request_id=f"return_{spare_usage_id}_{datetime.now().timestamp()}",
        )

        usage.returned_quantity += return_quantity
        if usage.returned_quantity >= usage.quantity:
            usage.is_returned = True
        usage.returned_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(usage)
        return usage

    def submit_quote(self, request: AdditionalQuoteRequest) -> FulfillmentRecord:
        idempotent_key = generate_idempotent_key(
            "quote", request.request_id, request.fulfillment_id
        )

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        if not can_transition(fulfillment.status, FulfillmentStatus.QUOTING):
            raise OrderStatusInvalidException(fulfillment.status, FulfillmentStatus.QUOTING)

        fulfillment.additional_quote_amount = request.additional_quote_amount
        fulfillment.quote_approved = False
        fulfillment.status = FulfillmentStatus.QUOTING

        order = self.order_service.get_by_id(fulfillment.order_id)
        if order:
            order.status = OrderStatus.QUOTING

        self.db.commit()
        self.db.refresh(fulfillment)
        return fulfillment

    def approve_quote(self, request: QuoteApproveRequest) -> FulfillmentRecord:
        idempotent_key = generate_idempotent_key(
            "quote_approve", request.request_id, request.fulfillment_id
        )

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        if fulfillment.status != FulfillmentStatus.QUOTING:
            raise OrderStatusInvalidException(fulfillment.status, FulfillmentStatus.QUOTING)

        if request.approved:
            fulfillment.quote_approved = True
            fulfillment.quote_approved_at = datetime.utcnow()
            fulfillment.quote_approved_by = request.remark or "customer"
            fulfillment.status = FulfillmentStatus.WORKING

            order = self.order_service.get_by_id(fulfillment.order_id)
            if order:
                order.status = OrderStatus.WORKING
                order.actual_amount += fulfillment.additional_quote_amount
        else:
            fulfillment.status = FulfillmentStatus.WORKING
            order = self.order_service.get_by_id(fulfillment.order_id)
            if order:
                order.status = OrderStatus.WORKING

        self.db.commit()
        self.db.refresh(fulfillment)
        return fulfillment

    def sign_confirm(self, request: CustomerSignatureRequest) -> CustomerSignature:
        idempotent_key = generate_idempotent_key(
            "signature", request.request_id, request.fulfillment_id
        )
        existing = self.db.query(CustomerSignature).filter(
            CustomerSignature.id == idempotent_key
        ).first()
        if existing:
            raise IdempotentViolationException(request.request_id)

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        signature = CustomerSignature(
            fulfillment_id=request.fulfillment_id,
            signer_name=request.signer_name,
            signer_phone=request.signer_phone,
            signature_url=request.signature_url,
            signed_at=datetime.utcnow(),
            confirmed_items=request.confirmed_items,
            total_amount=request.total_amount,
        )
        self.db.add(signature)
        self.db.commit()
        self.db.refresh(signature)
        return signature

    def complete(self, request: CompleteFulfillmentRequest) -> FulfillmentRecord:
        idempotent_key = generate_idempotent_key(
            "complete_fulfillment", request.request_id, request.fulfillment_id
        )

        fulfillment = self.get_by_id(request.fulfillment_id)
        if not fulfillment:
            raise OrderNotFoundException(request.fulfillment_id)

        if not can_transition(fulfillment.status, FulfillmentStatus.COMPLETED):
            raise OrderStatusInvalidException(fulfillment.status, FulfillmentStatus.COMPLETED)

        fulfillment.actual_work_hours = request.actual_work_hours
        fulfillment.fault_found = request.fault_found
        fulfillment.solution_description = request.solution_description
        fulfillment.customer_remark = request.customer_remark
        fulfillment.status = FulfillmentStatus.COMPLETED
        fulfillment.completed_at = datetime.utcnow()

        order = self.order_service.get_by_id(fulfillment.order_id)
        if order:
            order.status = OrderStatus.COMPLETED

        self.db.commit()
        self.db.refresh(fulfillment)
        return fulfillment

    def get_by_id(self, fulfillment_id: str) -> Optional[FulfillmentRecord]:
        return self.db.query(FulfillmentRecord).filter(
            FulfillmentRecord.id == fulfillment_id,
            FulfillmentRecord.is_deleted == False
        ).first()

    def get_by_order_id(self, order_id: str) -> Optional[FulfillmentRecord]:
        return self.db.query(FulfillmentRecord).filter(
            FulfillmentRecord.order_id == order_id,
            FulfillmentRecord.is_deleted == False
        ).first()

    def list(
        self,
        page_params: PageParams,
        engineer_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Tuple[List[FulfillmentRecord], int]:
        query = self.db.query(FulfillmentRecord).filter(FulfillmentRecord.is_deleted == False)

        if engineer_id:
            query = query.filter(FulfillmentRecord.engineer_id == engineer_id)
        if status:
            query = query.filter(FulfillmentRecord.status == status)

        total = query.count()
        items = query.order_by(FulfillmentRecord.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total
