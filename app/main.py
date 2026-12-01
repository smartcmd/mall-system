"""FastAPI 应用入口与 RESTful 接口路由定义。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import APP_VERSION, BASE_DIR
from app.database import init_db
from app.services.auth import SESSION_STORE, authenticate_user, generate_captcha
from app.services.order import (
    claim_coupon,
    create_coupon_template,
    list_coupon_templates,
    list_products,
    list_user_coupons,
    list_user_orders,
    preview_or_create_order,
)

init_db()

app = FastAPI(title="mall-system 电商促销系统", version=APP_VERSION)
STATIC_DIR = BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class LoginRequest(BaseModel):
    username: str = ""
    password: str = ""
    captcha_id: str = ""
    captcha_code: str = ""


class ClaimRequest(BaseModel):
    template_id: str


class OrderRequest(BaseModel):
    product_id: str
    quantity: Any
    user_coupon_id: Optional[str] = None


def _require_user(x_token: Optional[str]) -> dict:
    if not x_token or x_token not in SESSION_STORE:
        raise HTTPException(status_code=401, detail="请先登录系统")
    return SESSION_STORE[x_token]


@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health():
    return {"status": "ok", "version": APP_VERSION}


@app.get("/api/captcha")
def get_captcha():
    captcha_id, code, svg = generate_captcha()
    return {"captcha_id": captcha_id, "svg": svg, "debug_hint": code}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    ok, msg, user = authenticate_user(
        username=req.username,
        password=req.password,
        captcha_id=req.captcha_id,
        captcha_input=req.captcha_code,
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})
    return {"ok": True, "message": msg, "user": user}


@app.post("/api/auth/logout")
def logout(x_token: Optional[str] = Header(default=None)):
    if x_token:
        SESSION_STORE.pop(x_token, None)
    return {"ok": True, "message": "已退出登录"}


@app.get("/api/products")
def api_products(keyword: str = ""):
    return {"ok": True, "items": list_products(keyword)}


@app.get("/api/coupons/templates")
def api_coupon_templates():
    return {"ok": True, "items": list_coupon_templates()}


@app.get("/api/coupons/my")
def api_my_coupons(x_token: Optional[str] = Header(default=None)):
    user = _require_user(x_token)
    return {"ok": True, "items": list_user_coupons(user["id"])}


@app.post("/api/coupons/claim")
def api_claim_coupon(req: ClaimRequest, x_token: Optional[str] = Header(default=None)):
    user = _require_user(x_token)
    ok, msg, data = claim_coupon(user["id"], req.template_id)
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})
    return {"ok": True, "message": msg, "data": data}


@app.post("/api/orders/preview")
def api_preview_order(req: OrderRequest, x_token: Optional[str] = Header(default=None)):
    user = _require_user(x_token)
    ok, msg, data = preview_or_create_order(
        user_id=user["id"],
        product_id=req.product_id,
        raw_quantity=req.quantity,
        user_coupon_id=req.user_coupon_id or None,
        commit_order=False,
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})
    return {"ok": True, "message": msg, "data": data}


@app.post("/api/orders")
def api_create_order(req: OrderRequest, x_token: Optional[str] = Header(default=None)):
    user = _require_user(x_token)
    ok, msg, data = preview_or_create_order(
        user_id=user["id"],
        product_id=req.product_id,
        raw_quantity=req.quantity,
        user_coupon_id=req.user_coupon_id or None,
        commit_order=True,
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})
    return {"ok": True, "message": msg, "data": data}


@app.get("/api/orders/my")
def api_my_orders(x_token: Optional[str] = Header(default=None)):
    user = _require_user(x_token)
    return {"ok": True, "items": list_user_orders(user["id"])}


@app.post("/api/admin/coupons")
def api_admin_create_coupon(
    payload: Dict[str, Any], x_token: Optional[str] = Header(default=None)
):
    user = _require_user(x_token)
    if user["role"] != "admin":
        return JSONResponse(status_code=403, content={"ok": False, "message": "仅促销管理员可执行此操作"})
    ok, msg, data = create_coupon_template(payload)
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})
    return {"ok": True, "message": msg, "data": data}
