from __future__ import annotations

from datetime import date
from typing import Dict

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select, case
from sqlalchemy.orm import Session

from ..auth import require_login
from ..database import get_db
from ..models import FIMTransaction, Material, WorkOrder, WorkOrderAllotment
from ..utils import infer_movement_types, is_within_period

router = APIRouter(prefix="/transactions", tags=["transactions"]) 


def summarize_group_usage(db: Session, work_order_id: int) -> Dict[str, float]:
    # Sum issue minus return per group
    stmt = (
        select(
            Material.group_code,
            func.sum(
                case(
                    (FIMTransaction.is_issue == True, FIMTransaction.quantity),
                    else_=-FIMTransaction.quantity,
                )
            ),
        )
        .join(Material, Material.id == FIMTransaction.material_id)
        .where(FIMTransaction.work_order_id == work_order_id)
        .group_by(Material.group_code)
    )
    rows = db.execute(stmt).all()
    return {g: (qty or 0.0) for g, qty in rows}


def material_issued_qty(db: Session, work_order_id: int, material_id: int) -> float:
    stmt = (
        select(
            func.coalesce(
                func.sum(
                    case(
                        (FIMTransaction.is_issue == True, FIMTransaction.quantity),
                        else_=-FIMTransaction.quantity,
                    )
                ),
                0.0,
            )
        )
        .where(FIMTransaction.work_order_id == work_order_id, FIMTransaction.material_id == material_id)
    )
    return float(db.scalar(stmt) or 0.0)


@router.get("/", response_class=HTMLResponse)
async def tx_home(request: Request, db: Session = Depends(get_db), user=Depends(require_login)):
    return request.app.state.templates.TemplateResponse("transactions/home.html", {"request": request})


@router.post("/select", response_class=HTMLResponse)
async def tx_select(
    request: Request,
    sap_order_number: str = Form(...),
    db: Session = Depends(get_db),
    user=Depends(require_login),
):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    recent = db.scalars(
        select(FIMTransaction)
        .where(FIMTransaction.work_order_id == wo.id)
        .order_by(FIMTransaction.id.desc())
        .limit(10)
    ).all()

    usage = summarize_group_usage(db, wo.id)

    materials = db.scalars(select(Material).order_by(Material.group_code, Material.material_code)).all()
    allotments = {a.group_code: a.allotted_quantity for a in wo.allotments}

    return request.app.state.templates.TemplateResponse(
        "transactions/form.html",
        {
            "request": request,
            "work_order": wo,
            "recent": recent,
            "usage": usage,
            "allotments": allotments,
            "materials": materials,
        },
    )


@router.post("/submit")
async def tx_submit(
    request: Request,
    db: Session = Depends(get_db),
    sap_order_number: str = Form(...),
    movement: str = Form(...),  # "Issue" or "Return" from dropdown; not stored
    material_id: int = Form(...),
    quantity: float = Form(...),
    control_number: str = Form(...),
    control_date: date = Form(...),
    user=Depends(require_login),
):
    if len(control_number) != 10 or not control_number.isdigit():
        raise HTTPException(status_code=400, detail="Control number must be 10 digits")

    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    is_issue = movement.lower() == "issue"

    # Period constraint
    today = control_date
    if not is_within_period(today, wo.start_date, wo.end_date) and is_issue:
        raise HTTPException(status_code=400, detail="Cannot issue: work order period expired")

    material = db.get(Material, material_id)
    if not material:
        raise HTTPException(status_code=400, detail="Invalid material")

    # Group allotment check for issue
    if is_issue:
        group_usage = summarize_group_usage(db, wo.id)
        current_group_issued = group_usage.get(material.group_code, 0.0)
        allotment = next((a for a in wo.allotments if a.group_code == material.group_code), None)
        allotted_qty = allotment.allotted_quantity if allotment else 0.0
        if current_group_issued + quantity > allotted_qty + 1e-9:
            raise HTTPException(status_code=400, detail="Issue exceeds allotted group quantity")

    # Return cannot exceed total issued for that material
    if not is_issue:
        net_issued_material = material_issued_qty(db, wo.id, material_id)
        if quantity > net_issued_material + 1e-9:
            raise HTTPException(status_code=400, detail="Return exceeds issued quantity for material")

    mvmt_type = infer_movement_types(wo.sap_order_number, wo.location_type, is_issue)

    tx = FIMTransaction(
        work_order_id=wo.id,
        material_id=material_id,
        movement_type=mvmt_type,
        is_issue=is_issue,
        quantity=quantity,
        control_number=control_number,
        control_date=control_date,
    )
    db.add(tx)
    db.commit()

    # Success dialog simulated via query param
    return RedirectResponse(url=f"/transactions/success?work_order={sap_order_number}&tx_id={tx.id}", status_code=303)


@router.get("/success", response_class=HTMLResponse)
async def tx_success(request: Request, work_order: str, tx_id: int, db: Session = Depends(get_db), user=Depends(require_login)):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == work_order))
    return request.app.state.templates.TemplateResponse(
        "transactions/success.html",
        {"request": request, "work_order": wo, "tx_id": tx_id},
    )
