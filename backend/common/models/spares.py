from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, Text, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel


class Warehouse(BaseModel):
    __tablename__ = "warehouses"

    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=False, index=True)

    province = Column(String(50))
    city = Column(String(50))
    district = Column(String(50))
    address = Column(String(200))

    manager_id = Column(String(36))
    phone = Column(String(20))

    status = Column(String(20), default="active")


class SparePart(BaseModel):
    __tablename__ = "spare_parts"

    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=False, index=True)
    barcode = Column(String(50), index=True)

    category = Column(String(50))
    brand = Column(String(50))
    model = Column(String(100))
    specification = Column(String(200))

    unit = Column(String(20), default="pcs")
    cost_price = Column(Float, default=0.0)
    sale_price = Column(Float, default=0.0)

    stock_quantity = Column(Integer, default=0)
    reserved_quantity = Column(Integer, default=0)
    available_quantity = Column(Integer, default=0)

    min_stock = Column(Integer, default=0)
    max_stock = Column(Integer, default=1000)

    warehouse_id = Column(String(36), ForeignKey("warehouses.id"), nullable=True)

    status = Column(String(20), default="active")
    description = Column(Text)
    image_url = Column(String(255))

    warehouse = relationship("Warehouse")
    stock_transactions = relationship("StockTransaction", back_populates="spare_part")


class StockTransaction(BaseModel):
    __tablename__ = "stock_transactions"

    spare_part_id = Column(String(36), ForeignKey("spare_parts.id"), nullable=False, index=True)
    warehouse_id = Column(String(36), ForeignKey("warehouses.id"), nullable=True)

    transaction_type = Column(String(30), nullable=False, index=True)
    transaction_no = Column(String(50), unique=True, nullable=False, index=True)

    quantity_before = Column(Integer, nullable=False)
    quantity_change = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)

    reference_type = Column(String(30))
    reference_id = Column(String(36), index=True)

    unit_price = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)

    operator_id = Column(String(36))
    operator_name = Column(String(100))

    remark = Column(String(500))

    idempotent_key = Column(String(64), unique=True, nullable=False, index=True)

    spare_part = relationship("SparePart", back_populates="stock_transactions")
    warehouse = relationship("Warehouse")
