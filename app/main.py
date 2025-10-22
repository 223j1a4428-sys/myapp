from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth
from .auth import get_current_user, hash_password, require_admin, require_login, verify_password
from .database import Base, engine, get_db
from .models import MaterialCategory, MaterialGroup, User
from .routers import materials, reports, transactions, work_orders

app = FastAPI()

# Sessions (signed cookies) via Starlette
from starlette.middleware.sessions import SessionMiddleware
app.add_middleware(SessionMiddleware, secret_key="dev-secret-change")

# Templates
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent.parent / "static"), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
def now():
    return datetime.now()
templates.env.globals.update(now=now)
app.state.templates = templates


@app.on_event("startup")
async def on_startup():
    # Create tables
    Base.metadata.create_all(bind=engine)
    # Seed admin and groups/categories if first run
    with next(get_db()) as db:
        seed_data(db)


def seed_data(db: Session):
    # Admin user
    if not db.scalar(select(User).where(User.username == "admin")):
        db.add(User(username="admin", password_hash=hash_password("admin123"), is_admin=True))
        db.commit()

    # Groups
    default_groups = [
        ("G1", "Cement"),
        ("G2", "Steel"),
        ("G3", "Pipes"),
        ("G4", "Roof top Sheets"),
        ("G5", "Others"),
    ]
    for code, name in default_groups:
        if not db.get(MaterialGroup, code):
            db.add(MaterialGroup(code=code, name=name))
    db.commit()

    # Categories for Steel and Others
    steel_categories = ["Tor Steel", "Angles", "Channels", "Beams", "Plates", "Chequered plates", "Flats"]
    for name in steel_categories:
        if not db.scalar(select(MaterialCategory).where(MaterialCategory.group_code == "G2", MaterialCategory.name == name)):
            db.add(MaterialCategory(group_code="G2", name=name))
    others_categories = ["Bitumen", "Others"]
    for name in others_categories:
        if not db.scalar(select(MaterialCategory).where(MaterialCategory.group_code == "G5", MaterialCategory.name == name)):
            db.add(MaterialCategory(group_code="G5", name=name))
    db.commit()


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return app.state.templates.TemplateResponse("home.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return app.state.templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == username))
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Invalid credentials")
    request.session["user_id"] = user.id
    return RedirectResponse(url="/", status_code=303)


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)


@app.get("/me")
async def me(user=Depends(get_current_user)):
    if not user:
        return {"user": None}
    return {"user": {"username": user.username, "is_admin": user.is_admin}}


# Routers
app.include_router(work_orders.router)
app.include_router(materials.router)
app.include_router(transactions.router)
app.include_router(reports.router)
