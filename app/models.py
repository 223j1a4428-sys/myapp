from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    String,
    Date,
    DateTime,
    Integer,
    Float,
    ForeignKey,
    UniqueConstraint,
    Enum,
    Boolean,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sap_order_number: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    sap_order_date: Mapped[date]
    description: Mapped[str] = mapped_column(String(255))
    work_order_number: Mapped[str] = mapped_column(String(50))
    work_order_date: Mapped[date]
    start_date: Mapped[date]
    end_date: Mapped[date]
    vendor_name: Mapped[str] = mapped_column(String(255))
    vendor_code: Mapped[str] = mapped_column(String(50))
    location_type: Mapped[str] = mapped_column(String(20))  # Plant or Township

    # Relationships
    allotments: Mapped[list[WorkOrderAllotment]] = relationship(
        back_populates="work_order", cascade="all, delete-orphan"
    )
    transactions: Mapped[list[FIMTransaction]] = relationship(back_populates="work_order")


class WorkOrderAllotment(Base):
    __tablename__ = "work_order_allotments"
    __table_args__ = (
        UniqueConstraint("work_order_id", "group_code", name="uq_wo_group"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id", ondelete="CASCADE"))
    group_code: Mapped[str] = mapped_column(String(2))  # G1..G5
    allotted_quantity: Mapped[float] = mapped_column(Float, default=0.0)

    work_order: Mapped[WorkOrder] = relationship(back_populates="allotments")


class MaterialGroup(Base):
    __tablename__ = "material_groups"
    code: Mapped[str] = mapped_column(String(2), primary_key=True)  # G1..G5
    name: Mapped[str] = mapped_column(String(50), unique=True)


class MaterialCategory(Base):
    __tablename__ = "material_categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_code: Mapped[str] = mapped_column(ForeignKey("material_groups.code", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(50))

    group: Mapped[MaterialGroup] = relationship()

    __table_args__ = (
        UniqueConstraint("group_code", "name", name="uq_group_category"),
    )


class Material(Base):
    __tablename__ = "materials"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    material_code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    description: Mapped[str] = mapped_column(String(255))
    unit: Mapped[str] = mapped_column(String(20))

    group_code: Mapped[str] = mapped_column(ForeignKey("material_groups.code"))
    category_id: Mapped[Optional[int]] = mapped_column(ForeignKey("material_categories.id"), nullable=True)

    group: Mapped[MaterialGroup] = relationship()
    category: Mapped[Optional[MaterialCategory]] = relationship()


class FIMTransaction(Base):
    __tablename__ = "fim_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # running serial number
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"))
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))

    movement_type: Mapped[str] = mapped_column(String(3))  # Z17, Z18, Z19, Z13, Z20, Z14
    is_issue: Mapped[bool] = mapped_column(Boolean, nullable=False)
    quantity: Mapped[float] = mapped_column(Float)
    control_number: Mapped[str] = mapped_column(String(10))
    control_date: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    work_order: Mapped[WorkOrder] = relationship(back_populates="transactions")
    material: Mapped[Material] = relationship()

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_quantity_nonnegative"),
    )
