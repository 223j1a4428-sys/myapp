from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
import csv
import io

from ..auth import require_login
from ..database import get_db
from ..models import FIMTransaction, WorkOrder, Material

router = APIRouter(prefix="/reports", tags=["reports"]) 


@router.get("/", response_class=HTMLResponse)
async def reports_home(request: Request, user=Depends(require_login)):
    return request.app.state.templates.TemplateResponse("reports/home.html", {"request": request})


@router.post("/view", response_class=HTMLResponse)
async def reports_view(request: Request, sap_order_number: str = Form(...), db: Session = Depends(get_db), user=Depends(require_login)):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    txs = db.scalars(
        select(FIMTransaction).where(FIMTransaction.work_order_id == wo.id).order_by(FIMTransaction.id.asc())
    ).all()
    return request.app.state.templates.TemplateResponse(
        "reports/view.html",
        {"request": request, "work_order": wo, "transactions": txs},
    )


@router.post("/download")
async def reports_download(sap_order_number: str = Form(...), db: Session = Depends(get_db), user=Depends(require_login)):
    wo = db.scalar(select(WorkOrder).where(WorkOrder.sap_order_number == sap_order_number))
    txs = db.scalars(
        select(FIMTransaction).where(FIMTransaction.work_order_id == wo.id).order_by(FIMTransaction.id.asc())
    ).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "TX_ID",
        "SAP_ORDER",
        "WORK_ORDER_NO",
        "VENDOR",
        "LOCATION",
        "MATERIAL_CODE",
        "MATERIAL_DESC",
        "UNIT",
        "GROUP",
        "MOVEMENT",
        "IS_ISSUE",
        "QTY",
        "CONTROL_NO",
        "CONTROL_DATE",
        "CREATED_AT",
    ])
    for tx in txs:
        material = db.get(Material, tx.material_id)
        writer.writerow([
            tx.id,
            wo.sap_order_number,
            wo.work_order_number,
            wo.vendor_name,
            wo.location_type,
            material.material_code,
            material.description,
            material.unit,
            material.group_code,
            tx.movement_type,
            "Issue" if tx.is_issue else "Return",
            tx.quantity,
            tx.control_number,
            tx.control_date.isoformat(),
            tx.created_at.isoformat(),
        ])

    output.seek(0)
    headers = {
        "Content-Disposition": f"attachment; filename=report_{wo.sap_order_number}.csv"
    }
    return StreamingResponse(iter([output.read()]), media_type="text/csv", headers=headers)
