from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..database import get_db
from ..models import WorkOrder, WorkOrderAllotment

router = APIRouter(prefix="/admin/work-orders", tags=["work-orders"]) 


@router.get("/new", response_class=HTMLResponse)
async def new_work_order_page(request: Request, admin=Depends(require_admin)):
    return request.app.state.templates.TemplateResponse(
        "admin/work_order_new.html",
        {"request": request},
    )


@router.post("/new/confirm", response_class=HTMLResponse)
async def confirm_work_order(
    request: Request,
    sap_order_number: str = Form(...),
    sap_order_date: date = Form(...),
    description: str = Form(...),
    work_order_number: str = Form(...),
    work_order_date: date = Form(...),
    start_date: date = Form(...),
    end_date: date = Form(...),
    vendor_name: str = Form(...),
    vendor_code: str = Form(...),
    location_type: str = Form(...),
    g1_allotted: float = Form(0),
    g2_allotted: float = Form(0),
    g3_allotted: float = Form(0),
    g4_allotted: float = Form(0),
    g5_allotted: float = Form(0),
    admin=Depends(require_admin),
):
    # Render confirmation page with submitted values
    if len(sap_order_number) != 10 or not sap_order_number.isdigit():
        raise HTTPException(status_code=400, detail="SAP order number must be 10 digits")
    if location_type not in {"Plant", "Township"}:
        raise HTTPException(status_code=400, detail="Invalid location type")
    context = {
        "request": request,
        "form": {
            "sap_order_number": sap_order_number,
            "sap_order_date": sap_order_date,
            "description": description,
            "work_order_number": work_order_number,
            "work_order_date": work_order_date,
            "start_date": start_date,
            "end_date": end_date,
            "vendor_name": vendor_name,
            "vendor_code": vendor_code,
            "location_type": location_type,
            "g1_allotted": g1_allotted,
            "g2_allotted": g2_allotted,
            "g3_allotted": g3_allotted,
            "g4_allotted": g4_allotted,
            "g5_allotted": g5_allotted,
        },
    }
    return request.app.state.templates.TemplateResponse("admin/work_order_confirm.html", context)


@router.post("/new/submit")
async def submit_work_order(
    request: Request,
    db: Session = Depends(get_db),
    sap_order_number: str = Form(...),
    sap_order_date: date = Form(...),
    description: str = Form(...),
    work_order_number: str = Form(...),
    work_order_date: date = Form(...),
    start_date: date = Form(...),
    end_date: date = Form(...),
    vendor_name: str = Form(...),
    vendor_code: str = Form(...),
    location_type: str = Form(...),
    g1_allotted: float = Form(0),
    g2_allotted: float = Form(0),
    g3_allotted: float = Form(0),
    g4_allotted: float = Form(0),
    g5_allotted: float = Form(0),
    admin=Depends(require_admin),
):
    # Check existing
    exists = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if exists:
        raise HTTPException(status_code=400, detail="SAP order number already exists")
    wo = WorkOrder(
        sap_order_number=sap_order_number,
        sap_order_date=sap_order_date,
        description=description,
        work_order_number=work_order_number,
        work_order_date=work_order_date,
        start_date=start_date,
        end_date=end_date,
        vendor_name=vendor_name,
        vendor_code=vendor_code,
        location_type=location_type,
    )
    db.add(wo)
    db.flush()

    allotments = []
    for code, qty in ("G1", g1_allotted), ("G2", g2_allotted), ("G3", g3_allotted), ("G4", g4_allotted), ("G5", g5_allotted):
        allotments.append(
            WorkOrderAllotment(work_order_id=wo.id, group_code=code, allotted_quantity=float(qty or 0))
        )
    db.add_all(allotments)
    db.commit()

    return RedirectResponse(url=f"/admin/work-orders/{sap_order_number}", status_code=303)


@router.get("/{sap_order_number}", response_class=HTMLResponse)
async def show_work_order(request: Request, sap_order_number: str, db: Session = Depends(get_db), admin=Depends(require_admin)):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return request.app.state.templates.TemplateResponse(
        "admin/work_order_show.html",
        {"request": request, "work_order": wo},
    )


@router.get("/amend", response_class=HTMLResponse)
async def amend_search_page(request: Request, admin=Depends(require_admin)):
    return request.app.state.templates.TemplateResponse(
        "admin/work_order_amend_search.html",
        {"request": request},
    )


@router.post("/amend", response_class=HTMLResponse)
async def amend_form(
    request: Request,
    sap_order_number: str = Form(...),
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return request.app.state.templates.TemplateResponse(
        "admin/work_order_amend_form.html",
        {"request": request, "work_order": wo},
    )


@router.post("/amend/submit")
async def amend_submit(
    request: Request,
    db: Session = Depends(get_db),
    sap_order_number: str = Form(...),
    start_date: date = Form(...),
    end_date: date = Form(...),
    g1_allotted: float = Form(0),
    g2_allotted: float = Form(0),
    g3_allotted: float = Form(0),
    g4_allotted: float = Form(0),
    g5_allotted: float = Form(0),
    admin=Depends(require_admin),
):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    wo.start_date = start_date
    wo.end_date = end_date

    # Update allotments
    existing = {a.group_code: a for a in wo.allotments}
    for code, qty in ("G1", g1_allotted), ("G2", g2_allotted), ("G3", g3_allotted), ("G4", g4_allotted), ("G5", g5_allotted):
        if code in existing:
            existing[code].allotted_quantity = float(qty or 0)
        else:
            db.add(WorkOrderAllotment(work_order_id=wo.id, group_code=code, allotted_quantity=float(qty or 0)))
    db.commit()
    return RedirectResponse(url=f"/admin/work-orders/{sap_order_number}", status_code=303)
