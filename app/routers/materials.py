from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..database import get_db
from ..models import Material, MaterialCategory, MaterialGroup

router = APIRouter(prefix="/admin/materials", tags=["materials"]) 


@router.get("/", response_class=HTMLResponse)
async def materials_home(request: Request, db: Session = Depends(get_db), admin=Depends(require_admin)):
    groups = db.scalars(select(MaterialGroup)).all()
    categories = db.scalars(select(MaterialCategory)).all()
    materials = db.scalars(select(Material).order_by(Material.group_code, Material.material_code)).all()
    return request.app.state.templates.TemplateResponse(
        "admin/materials.html",
        {
            "request": request,
            "groups": groups,
            "categories": categories,
            "materials": materials,
        },
    )


@router.post("/group")
async def add_group(code: str = Form(...), name: str = Form(...), db: Session = Depends(get_db), admin=Depends(require_admin)):
    if db.get(MaterialGroup, code):
        raise HTTPException(status_code=400, detail="Group code exists")
    db.add(MaterialGroup(code=code, name=name))
    db.commit()
    return RedirectResponse("/admin/materials", status_code=303)


@router.post("/category")
async def add_category(group_code: str = Form(...), name: str = Form(...), db: Session = Depends(get_db), admin=Depends(require_admin)):
    exists = db.scalar(select(MaterialCategory).where(MaterialCategory.group_code == group_code, MaterialCategory.name == name))
    if exists:
        raise HTTPException(status_code=400, detail="Category exists")
    db.add(MaterialCategory(group_code=group_code, name=name))
    db.commit()
    return RedirectResponse("/admin/materials", status_code=303)


@router.post("/material")
async def add_material(
    material_code: str = Form(...),
    description: str = Form(...),
    unit: str = Form(...),
    group_code: str = Form(...),
    category_id: int | None = Form(None),
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    if db.scalar(select(Material).where(Material.material_code == material_code)):
        raise HTTPException(status_code=400, detail="Material code exists")
    db.add(
        Material(
            material_code=material_code,
            description=description,
            unit=unit,
            group_code=group_code,
            category_id=category_id,
        )
    )
    db.commit()
    return RedirectResponse("/admin/materials", status_code=303)
