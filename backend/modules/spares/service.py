from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from common.models import SparePart, StockTransaction, Warehouse
from common.schemas import (
    SparePartCreate, SparePartUpdate,
    WarehouseCreate,
    PageParams,
)
from common.exceptions import (
    OrderNotFoundException,
    InsufficientStockException,
    IdempotentViolationException,
)
from common.utils import generate_idempotent_key, generate_transaction_no


class SpareService:
    def __init__(self, db: Session):
        self.db = db

    def create_warehouse(self, data: WarehouseCreate) -> Warehouse:
        warehouse = Warehouse(**data.model_dump())
        self.db.add(warehouse)
        self.db.commit()
        self.db.refresh(warehouse)
        return warehouse

    def get_warehouse_by_id(self, warehouse_id: str) -> Optional[Warehouse]:
        return self.db.query(Warehouse).filter(
            Warehouse.id == warehouse_id,
            Warehouse.is_deleted == False
        ).first()

    def list_warehouses(self) -> List[Warehouse]:
        return self.db.query(Warehouse).filter(
            Warehouse.is_deleted == False
        ).order_by(Warehouse.created_at.desc()).all()

    def create_spare(self, data: SparePartCreate) -> SparePart:
        spare_data = data.model_dump()
        spare_data["available_quantity"] = data.stock_quantity - 0

        spare = SparePart(**spare_data)
        self.db.add(spare)
        self.db.flush()

        if data.stock_quantity > 0:
            txn = StockTransaction(
                spare_part_id=spare.id,
                warehouse_id=data.warehouse_id,
                transaction_type="initial",
                transaction_no=generate_transaction_no("STK"),
                quantity_before=0,
                quantity_change=data.stock_quantity,
                quantity_after=data.stock_quantity,
                unit_price=data.cost_price,
                total_amount=data.stock_quantity * data.cost_price,
                idempotent_key=generate_idempotent_key("initial_stock", spare.id, datetime.now().timestamp()),
                remark="初始库存录入",
            )
            self.db.add(txn)

        self.db.commit()
        self.db.refresh(spare)
        return spare

    def update_spare(self, spare_id: str, data: SparePartUpdate) -> SparePart:
        spare = self.get_spare_by_id(spare_id)
        if not spare:
            raise OrderNotFoundException(spare_id)

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(spare, key, value)

        self.db.commit()
        self.db.refresh(spare)
        return spare

    def get_spare_by_id(self, spare_id: str) -> Optional[SparePart]:
        return self.db.query(SparePart).filter(
            SparePart.id == spare_id,
            SparePart.is_deleted == False
        ).first()

    def get_spare_by_code(self, code: str) -> Optional[SparePart]:
        return self.db.query(SparePart).filter(
            SparePart.code == code,
            SparePart.is_deleted == False
        ).first()

    def list_spares(
        self,
        page_params: PageParams,
        category: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        low_stock_only: bool = False,
    ) -> Tuple[List[SparePart], int]:
        query = self.db.query(SparePart).filter(SparePart.is_deleted == False)

        if category:
            query = query.filter(SparePart.category == category)
        if warehouse_id:
            query = query.filter(SparePart.warehouse_id == warehouse_id)
        if low_stock_only:
            query = query.filter(SparePart.available_quantity <= SparePart.min_stock)
        if page_params.keyword:
            query = query.filter(
                (SparePart.name.contains(page_params.keyword)) |
                (SparePart.code.contains(page_params.keyword)) |
                (SparePart.barcode.contains(page_params.keyword))
            )

        total = query.count()
        items = query.order_by(SparePart.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def stock_in(
        self,
        spare_part_id: str,
        quantity: int,
        unit_price: float,
        warehouse_id: Optional[str] = None,
        operator_id: Optional[str] = None,
        operator_name: Optional[str] = None,
        remark: Optional[str] = None,
        request_id: str = "",
    ) -> StockTransaction:
        idempotent_key = generate_idempotent_key("stock_in", request_id, spare_part_id, quantity)

        existing = self.db.query(StockTransaction).filter(
            StockTransaction.idempotent_key == idempotent_key,
            StockTransaction.is_deleted == False
        ).first()
        if existing:
            raise IdempotentViolationException(idempotent_key)

        spare = self.get_spare_by_id(spare_part_id)
        if not spare:
            raise OrderNotFoundException(spare_part_id)

        qty_before = spare.stock_quantity
        qty_after = qty_before + quantity

        txn = StockTransaction(
            spare_part_id=spare_part_id,
            warehouse_id=warehouse_id or spare.warehouse_id,
            transaction_type="in",
            transaction_no=generate_transaction_no("STK"),
            quantity_before=qty_before,
            quantity_change=quantity,
            quantity_after=qty_after,
            unit_price=unit_price,
            total_amount=quantity * unit_price,
            operator_id=operator_id,
            operator_name=operator_name,
            remark=remark or "库存入库",
            idempotent_key=idempotent_key,
        )
        self.db.add(txn)

        spare.stock_quantity = qty_after
        spare.available_quantity = qty_after - spare.reserved_quantity

        self.db.commit()
        self.db.refresh(txn)
        return txn

    def stock_out(
        self,
        spare_part_id: str,
        quantity: int,
        unit_price: float,
        warehouse_id: Optional[str] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
        operator_id: Optional[str] = None,
        operator_name: Optional[str] = None,
        remark: Optional[str] = None,
        request_id: str = "",
    ) -> StockTransaction:
        idempotent_key = generate_idempotent_key("stock_out", request_id, spare_part_id, quantity)

        existing = self.db.query(StockTransaction).filter(
            StockTransaction.idempotent_key == idempotent_key,
            StockTransaction.is_deleted == False
        ).first()
        if existing:
            raise IdempotentViolationException(idempotent_key)

        spare = self.get_spare_by_id(spare_part_id)
        if not spare:
            raise OrderNotFoundException(spare_part_id)

        if spare.available_quantity < quantity:
            raise InsufficientStockException(spare_part_id, quantity, spare.available_quantity)

        qty_before = spare.stock_quantity
        qty_after = qty_before - quantity

        txn = StockTransaction(
            spare_part_id=spare_part_id,
            warehouse_id=warehouse_id or spare.warehouse_id,
            transaction_type="out",
            transaction_no=generate_transaction_no("STK"),
            quantity_before=qty_before,
            quantity_change=-quantity,
            quantity_after=qty_after,
            unit_price=unit_price,
            total_amount=quantity * unit_price,
            reference_type=reference_type,
            reference_id=reference_id,
            operator_id=operator_id,
            operator_name=operator_name,
            remark=remark or "库存出库",
            idempotent_key=idempotent_key,
        )
        self.db.add(txn)

        spare.stock_quantity = qty_after
        spare.available_quantity = qty_after - spare.reserved_quantity

        self.db.commit()
        self.db.refresh(txn)
        return txn

    def stock_return(
        self,
        spare_part_id: str,
        quantity: int,
        warehouse_id: Optional[str] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
        operator_id: Optional[str] = None,
        operator_name: Optional[str] = None,
        remark: Optional[str] = None,
        request_id: str = "",
    ) -> StockTransaction:
        idempotent_key = generate_idempotent_key("stock_return", request_id, spare_part_id, quantity)

        existing = self.db.query(StockTransaction).filter(
            StockTransaction.idempotent_key == idempotent_key,
            StockTransaction.is_deleted == False
        ).first()
        if existing:
            raise IdempotentViolationException(idempotent_key)

        spare = self.get_spare_by_id(spare_part_id)
        if not spare:
            raise OrderNotFoundException(spare_part_id)

        qty_before = spare.stock_quantity
        qty_after = qty_before + quantity

        txn = StockTransaction(
            spare_part_id=spare_part_id,
            warehouse_id=warehouse_id or spare.warehouse_id,
            transaction_type="return",
            transaction_no=generate_transaction_no("STK"),
            quantity_before=qty_before,
            quantity_change=quantity,
            quantity_after=qty_after,
            unit_price=0,
            total_amount=0,
            reference_type=reference_type,
            reference_id=reference_id,
            operator_id=operator_id,
            operator_name=operator_name,
            remark=remark or "库存退回",
            idempotent_key=idempotent_key,
        )
        self.db.add(txn)

        spare.stock_quantity = qty_after
        spare.available_quantity = qty_after - spare.reserved_quantity

        self.db.commit()
        self.db.refresh(txn)
        return txn

    def reserve_stock(
        self,
        spare_part_id: str,
        quantity: int,
        request_id: str = "",
    ) -> SparePart:
        idempotent_key = generate_idempotent_key("reserve", request_id, spare_part_id, quantity)

        spare = self.get_spare_by_id(spare_part_id)
        if not spare:
            raise OrderNotFoundException(spare_part_id)

        if spare.available_quantity < quantity:
            raise InsufficientStockException(spare_part_id, quantity, spare.available_quantity)

        spare.reserved_quantity += quantity
        spare.available_quantity = spare.stock_quantity - spare.reserved_quantity

        self.db.commit()
        self.db.refresh(spare)
        return spare

    def release_reserved_stock(
        self,
        spare_part_id: str,
        quantity: int,
    ) -> SparePart:
        spare = self.get_spare_by_id(spare_part_id)
        if not spare:
            raise OrderNotFoundException(spare_part_id)

        release_qty = min(quantity, spare.reserved_quantity)
        spare.reserved_quantity -= release_qty
        spare.available_quantity = spare.stock_quantity - spare.reserved_quantity

        self.db.commit()
        self.db.refresh(spare)
        return spare

    def list_transactions(
        self,
        page_params: PageParams,
        spare_part_id: Optional[str] = None,
        transaction_type: Optional[str] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
    ) -> Tuple[List[StockTransaction], int]:
        query = self.db.query(StockTransaction).filter(StockTransaction.is_deleted == False)

        if spare_part_id:
            query = query.filter(StockTransaction.spare_part_id == spare_part_id)
        if transaction_type:
            query = query.filter(StockTransaction.transaction_type == transaction_type)
        if reference_type:
            query = query.filter(StockTransaction.reference_type == reference_type)
        if reference_id:
            query = query.filter(StockTransaction.reference_id == reference_id)

        total = query.count()
        items = query.order_by(StockTransaction.created_at.desc()) \
            .offset(page_params.offset).limit(page_params.limit).all()
        return items, total

    def delete_spare(self, spare_id: str) -> None:
        spare = self.get_spare_by_id(spare_id)
        if spare:
            spare.is_deleted = True
            self.db.commit()

    def check_low_stock(self) -> List[SparePart]:
        return self.db.query(SparePart).filter(
            SparePart.is_deleted == False,
            SparePart.available_quantity <= SparePart.min_stock,
            SparePart.status == "active",
        ).order_by(SparePart.available_quantity.asc()).all()
