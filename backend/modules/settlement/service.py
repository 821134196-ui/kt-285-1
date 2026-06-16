from datetime import datetime
from io import BytesIO
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import (
    Settlement, SettlementDetail, CommissionRecord,
    Order, FulfillmentRecord, SpareUsage,
)
from common.schemas import (
    SettlementCreate,
    SettlementExportRequest,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    IdempotentViolationException,
    OrderStatusInvalidException,
)
from common.config import settings
from common.utils import generate_idempotent_key, generate_serial_no
from modules.order.states import OrderStatus

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False


class SettlementService:
    def __init__(self, db: Session):
        self.db = db

    def create_settlement(self, data: SettlementCreate) -> Settlement:
        idempotent_key = generate_idempotent_key("settlement", data.request_id, data.order_id)

        existing = self.db.query(Settlement).filter(
            Settlement.order_id == data.order_id,
            Settlement.is_deleted == False
        ).first()
        if existing:
            raise IdempotentViolationException(data.request_id)

        order = self.db.query(Order).filter(
            Order.id == data.order_id,
            Order.is_deleted == False
        ).first()
        if not order:
            raise OrderNotFoundException(data.order_id)

        if order.status not in [OrderStatus.COMPLETED, OrderStatus.SETTLED]:
            raise OrderStatusInvalidException(order.status, "completed/settled")

        if not order.engineer_id:
            raise OrderStatusInvalidException(order.status, "订单无工程师")

        total_before_discount = (
            data.service_fee
            + data.parts_fee
            + data.doorstep_fee
            + data.other_fee
        )
        total_amount = total_before_discount - data.discount_amount - data.coupon_amount

        platform_commission_rate = data.platform_commission_rate
        platform_commission = total_amount * platform_commission_rate
        engineer_revenue_rate = 1.0 - platform_commission_rate
        engineer_revenue = total_amount * engineer_revenue_rate

        settlement = Settlement(
            order_id=data.order_id,
            engineer_id=order.engineer_id,
            settlement_no=generate_serial_no("SET"),
            service_fee=data.service_fee,
            parts_fee=data.parts_fee,
            doorstep_fee=data.doorstep_fee,
            other_fee=data.other_fee,
            total_amount=total_amount,
            discount_amount=data.discount_amount,
            coupon_amount=data.coupon_amount,
            platform_commission_rate=platform_commission_rate,
            platform_commission=platform_commission,
            engineer_revenue=engineer_revenue,
            engineer_revenue_rate=engineer_revenue_rate,
            payment_method=data.payment_method,
            payment_transaction_id=data.payment_transaction_id,
            status="pending",
            settlement_period=data.settlement_period,
            remark=data.remark,
        )
        self.db.add(settlement)
        self.db.flush()

        self._create_settlement_details(settlement, data, order)

        self._create_commission_records(settlement, order)

        if order.status == OrderStatus.COMPLETED:
            order.status = OrderStatus.SETTLED
            order.actual_amount = total_amount

        self.db.commit()
        self.db.refresh(settlement)
        return settlement

    def _create_settlement_details(
        self,
        settlement: Settlement,
        data: SettlementCreate,
        order: Order,
    ) -> None:
        items = []

        if data.service_fee > 0:
            items.append(SettlementDetail(
                settlement_id=settlement.id,
                item_type="service",
                item_name="工时费",
                item_code="SVC001",
                quantity=1,
                unit_price=data.service_fee,
                total_price=data.service_fee,
                cost_price=0,
                profit=data.service_fee,
            ))

        if data.doorstep_fee > 0:
            items.append(SettlementDetail(
                settlement_id=settlement.id,
                item_type="doorstep",
                item_name="上门费",
                item_code="DSF001",
                quantity=1,
                unit_price=data.doorstep_fee,
                total_price=data.doorstep_fee,
                cost_price=0,
                profit=data.doorstep_fee,
            ))

        if data.parts_fee > 0:
            fulfillment = self.db.query(FulfillmentRecord).filter(
                FulfillmentRecord.order_id == order.id,
                FulfillmentRecord.is_deleted == False
            ).first()

            if fulfillment:
                spare_usages = self.db.query(SpareUsage).filter(
                    SpareUsage.fulfillment_id == fulfillment.id,
                    SpareUsage.is_deleted == False,
                    SpareUsage.is_returned == False,
                ).all()

                for usage in spare_usages:
                    qty = usage.quantity - usage.returned_quantity
                    if qty > 0:
                        items.append(SettlementDetail(
                            settlement_id=settlement.id,
                            item_type="parts",
                            item_name=usage.spare_part.name if usage.spare_part else "备件",
                            item_code=usage.spare_part.code if usage.spare_part else "",
                            quantity=qty,
                            unit_price=usage.unit_price,
                            total_price=qty * usage.unit_price,
                            cost_price=usage.unit_price * 0.6,
                            profit=qty * usage.unit_price * 0.4,
                            spare_part_id=usage.spare_part_id,
                        ))
            else:
                items.append(SettlementDetail(
                    settlement_id=settlement.id,
                    item_type="parts",
                    item_name="配件费",
                    item_code="PRT001",
                    quantity=1,
                    unit_price=data.parts_fee,
                    total_price=data.parts_fee,
                    cost_price=data.parts_fee * 0.6,
                    profit=data.parts_fee * 0.4,
                ))

        if data.other_fee > 0:
            items.append(SettlementDetail(
                settlement_id=settlement.id,
                item_type="other",
                item_name="其他费用",
                item_code="OTH001",
                quantity=1,
                unit_price=data.other_fee,
                total_price=data.other_fee,
                cost_price=0,
                profit=data.other_fee,
            ))

        if data.discount_amount > 0:
            items.append(SettlementDetail(
                settlement_id=settlement.id,
                item_type="discount",
                item_name="折扣",
                item_code="DSC001",
                quantity=1,
                unit_price=-data.discount_amount,
                total_price=-data.discount_amount,
                cost_price=0,
                profit=-data.discount_amount,
            ))

        if data.coupon_amount > 0:
            items.append(SettlementDetail(
                settlement_id=settlement.id,
                item_type="coupon",
                item_name="优惠券",
                item_code="CPN001",
                quantity=1,
                unit_price=-data.coupon_amount,
                total_price=-data.coupon_amount,
                cost_price=0,
                profit=-data.coupon_amount,
            ))

        for item in items:
            self.db.add(item)

    def _create_commission_records(
        self,
        settlement: Settlement,
        order: Order,
    ) -> None:
        if settlement.engineer_revenue > 0:
            commission = CommissionRecord(
                settlement_id=settlement.id,
                engineer_id=settlement.engineer_id,
                commission_no=generate_serial_no("COM"),
                commission_type="engineer_revenue",
                amount=settlement.engineer_revenue,
                rate=settlement.engineer_revenue_rate,
                base_amount=settlement.total_amount,
                status="pending",
                remark="工程师服务分成",
            )
            self.db.add(commission)

        if settlement.platform_commission > 0:
            commission = CommissionRecord(
                settlement_id=settlement.id,
                engineer_id=settlement.engineer_id,
                commission_no=generate_serial_no("COM"),
                commission_type="platform_commission",
                amount=settlement.platform_commission,
                rate=settlement.platform_commission_rate,
                base_amount=settlement.total_amount,
                status="pending",
                remark="平台抽佣",
            )
            self.db.add(commission)

    def confirm_settlement(self, settlement_id: str, operator: str) -> Settlement:
        settlement = self.get_by_id(settlement_id)
        if not settlement:
            raise OrderNotFoundException(settlement_id)

        if settlement.status != "pending":
            raise OrderStatusInvalidException(settlement.status, "pending")

        settlement.status = "confirmed"
        settlement.settled_at = datetime.utcnow()
        settlement.settled_by = operator
        settlement.settlement_date = datetime.utcnow()

        order = self.db.query(Order).filter(
            Order.id == settlement.order_id,
            Order.is_deleted == False
        ).first()
        if order and order.status == OrderStatus.COMPLETED:
            order.status = OrderStatus.SETTLED

        for commission in settlement.commissions:
            if commission.commission_type == "engineer_revenue" and commission.status == "pending":
                commission.status = "distributed"
                commission.distributed_at = datetime.utcnow()

                engineer = commission.engineer
                if engineer:
                    engineer.balance += commission.amount

        self.db.commit()
        self.db.refresh(settlement)
        return settlement

    def get_by_id(self, settlement_id: str) -> Optional[Settlement]:
        return self.db.query(Settlement).filter(
            Settlement.id == settlement_id,
            Settlement.is_deleted == False
        ).first()

    def get_by_order_id(self, order_id: str) -> Optional[Settlement]:
        return self.db.query(Settlement).filter(
            Settlement.order_id == order_id,
            Settlement.is_deleted == False
        ).first()

    def list(
        self,
        page_params: PageParams,
        engineer_id: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Tuple[List[Settlement], int]:
        query = self.db.query(Settlement).filter(Settlement.is_deleted == False)

        if engineer_id:
            query = query.filter(Settlement.engineer_id == engineer_id)
        if status:
            query = query.filter(Settlement.status == status)
        if start_date:
            query = query.filter(Settlement.created_at >= start_date)
        if end_date:
            query = query.filter(Settlement.created_at <= end_date)
        if page_params.keyword:
            query = query.filter(
                (Settlement.settlement_no.contains(page_params.keyword)) |
                (Settlement.order_id.contains(page_params.keyword))
            )

        total = query.count()
        items = query.order_by(Settlement.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def export_settlements(
        self,
        request: SettlementExportRequest,
    ) -> Tuple[bytes, str]:
        if not EXCEL_AVAILABLE:
            raise ImportError("openpyxl is not installed")

        query = self.db.query(Settlement).filter(Settlement.is_deleted == False)

        if request.start_date:
            query = query.filter(Settlement.created_at >= request.start_date)
        if request.end_date:
            query = query.filter(Settlement.created_at <= request.end_date)
        if request.engineer_id:
            query = query.filter(Settlement.engineer_id == request.engineer_id)
        if request.status:
            query = query.filter(Settlement.status == request.status)

        settlements = query.order_by(Settlement.created_at.desc()).all()

        wb = Workbook()
        ws = wb.active
        ws.title = "结算单明细"

        headers = [
            "结算单号", "订单号", "工程师ID", "工程师姓名",
            "工时费", "配件费", "上门费", "其他费用",
            "折扣金额", "优惠券金额", "总金额",
            "平台抽佣(15%)", "工程师分成(85%)",
            "状态", "创建时间", "结算时间", "备注",
        ]

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.font = Font(bold=True, color="FFFFFF")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for row, settlement in enumerate(settlements, 2):
            engineer_name = settlement.engineer.name if settlement.engineer else ""
            order_no = settlement.order.order_no if settlement.order else ""

            ws.cell(row=row, column=1, value=settlement.settlement_no)
            ws.cell(row=row, column=2, value=order_no)
            ws.cell(row=row, column=3, value=settlement.engineer_id)
            ws.cell(row=row, column=4, value=engineer_name)
            ws.cell(row=row, column=5, value=settlement.service_fee)
            ws.cell(row=row, column=6, value=settlement.parts_fee)
            ws.cell(row=row, column=7, value=settlement.doorstep_fee)
            ws.cell(row=row, column=8, value=settlement.other_fee)
            ws.cell(row=row, column=9, value=settlement.discount_amount)
            ws.cell(row=row, column=10, value=settlement.coupon_amount)
            ws.cell(row=row, column=11, value=settlement.total_amount)
            ws.cell(row=row, column=12, value=settlement.platform_commission)
            ws.cell(row=row, column=13, value=settlement.engineer_revenue)
            ws.cell(row=row, column=14, value=settlement.status)
            ws.cell(row=row, column=15, value=settlement.created_at.strftime("%Y-%m-%d %H:%M:%S") if settlement.created_at else "")
            ws.cell(row=row, column=16, value=settlement.settled_at.strftime("%Y-%m-%d %H:%M:%S") if settlement.settled_at else "")
            ws.cell(row=row, column=17, value=settlement.remark or "")

        for col in range(1, len(headers) + 1):
            ws.column_dimensions[chr(64 + col)].width = 18

        output = BytesIO()
        wb.save(output)
        output.seek(0)

        filename = f"settlement_export_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
        return output.getvalue(), filename

    def summary_by_engineer(
        self,
        engineer_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict:
        query = self.db.query(Settlement).filter(
            Settlement.engineer_id == engineer_id,
            Settlement.is_deleted == False,
            Settlement.status == "confirmed",
        )

        if start_date:
            query = query.filter(Settlement.created_at >= start_date)
        if end_date:
            query = query.filter(Settlement.created_at <= end_date)

        settlements = query.all()

        total_count = len(settlements)
        total_amount = sum(s.total_amount for s in settlements)
        total_revenue = sum(s.engineer_revenue for s in settlements)
        total_commission = sum(s.platform_commission for s in settlements)

        return {
            "engineer_id": engineer_id,
            "total_orders": total_count,
            "total_amount": round(total_amount, 2),
            "total_revenue": round(total_revenue, 2),
            "total_commission": round(total_commission, 2),
            "start_date": start_date,
            "end_date": end_date,
        }

    def list_commissions(
        self,
        page_params: PageParams,
        engineer_id: Optional[str] = None,
        status: Optional[str] = None,
        commission_type: Optional[str] = None,
    ) -> Tuple[List[CommissionRecord], int]:
        query = self.db.query(CommissionRecord).filter(CommissionRecord.is_deleted == False)

        if engineer_id:
            query = query.filter(CommissionRecord.engineer_id == engineer_id)
        if status:
            query = query.filter(CommissionRecord.status == status)
        if commission_type:
            query = query.filter(CommissionRecord.commission_type == commission_type)

        total = query.count()
        items = query.order_by(CommissionRecord.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total
