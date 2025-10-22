from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, validator


class WorkOrderAllotmentIn(BaseModel):
    group_code: str
    allotted_quantity: float = 0


class WorkOrderCreateIn(BaseModel):
    sap_order_number: str = Field(min_length=10, max_length=10)
    sap_order_date: date
    description: str
    work_order_number: str
    work_order_date: date
    start_date: date
    end_date: date
    vendor_name: str
    vendor_code: str
    location_type: str  # Plant or Township
    allotments: list[WorkOrderAllotmentIn] = []

    @validator("location_type")
    def validate_location(cls, v):
        if v not in {"Plant", "Township"}:
            raise ValueError("location_type must be 'Plant' or 'Township'")
        return v


class MaterialIn(BaseModel):
    material_code: str
    description: str
    unit: str
    group_code: str
    category_id: Optional[int] = None


class TransactionIn(BaseModel):
    sap_order_number: str = Field(min_length=10, max_length=10)
    is_issue: bool
    material_id: int
    quantity: float
    control_number: str = Field(min_length=10, max_length=10)
    control_date: date
