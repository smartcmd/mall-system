"""商品查询、优惠券领取与订单结算服务模块。"""
from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.database import get_connection
from app.models import CouponInfo
from app.services.coupon import calculate_discount


def list_products(keyword: str = "") -> List[dict]:
    conn = get_connection()
    try:
        if keyword.strip():
            rows = conn.execute(
                "SELECT * FROM products WHERE name LIKE ? OR category LIKE ? ORDER BY id",
                (f"%{keyword.strip()}%", f"%{keyword.strip()}%"),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM products ORDER BY id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_coupon_templates() -> List[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM coupon_templates ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_user_coupons(user_id: int) -> List[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT uc.id AS user_coupon_id, uc.status, uc.claimed_at, uc.used_at,
                   ct.id AS template_id, ct.name, ct.coupon_type, ct.min_spend,
                   ct.discount_value, ct.max_discount, ct.expire_date
            FROM user_coupons uc
            JOIN coupon_templates ct ON uc.template_id = ct.id
            WHERE uc.user_id = ?
            ORDER BY uc.id
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def claim_coupon(user_id: int, template_id: str) -> Tuple[bool, str, Optional[dict]]:
    conn = get_connection()
    try:
        tpl = conn.execute(
            "SELECT * FROM coupon_templates WHERE id = ?", (template_id,)
        ).fetchone()
        if tpl is None:
            return False, "优惠券模板不存在", None
        if tpl["status"] != "ACTIVE":
            return False, "该优惠券活动已停用", None
        today = datetime.now().strftime("%Y-%m-%d")
        if tpl["expire_date"] < today:
            return False, "该优惠券活动已过期，无法领取", None
        if tpl["claimed_count"] >= tpl["total_quota"]:
            return False, "优惠券已领完", None

        uc_id = f"UC-{secrets.token_hex(3).upper()}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO user_coupons (id, user_id, template_id, status, claimed_at) VALUES (?, ?, ?, 'UNUSED', ?)",
            (uc_id, user_id, template_id, now_str),
        )
        conn.execute(
            "UPDATE coupon_templates SET claimed_count = claimed_count + 1 WHERE id = ?",
            (template_id,),
        )
        conn.commit()
        return True, f"领券成功（券号：{uc_id}）", {"user_coupon_id": uc_id, "template_id": template_id}
    finally:
        conn.close()


def create_coupon_template(payload: Dict[str, Any]) -> Tuple[bool, str, Optional[dict]]:
    tpl_id = str(payload.get("id", "")).strip()
    name = str(payload.get("name", "")).strip()
    ctype = str(payload.get("coupon_type", "")).strip()
    if not tpl_id or not name:
        return False, "优惠券编号与名称不能为空", None
    if ctype not in ("FULL_REDUCTION", "PERCENT_DISCOUNT"):
        return False, "优惠券类型仅支持 FULL_REDUCTION 或 PERCENT_DISCOUNT", None
    try:
        min_spend = float(payload.get("min_spend", 0))
        discount_value = float(payload.get("discount_value", 0))
        max_discount = float(payload.get("max_discount", discount_value))
        total_quota = int(payload.get("total_quota", 100))
    except (TypeError, ValueError):
        return False, "数值参数格式无效", None
    expire_date = str(payload.get("expire_date", "2027-12-31")).strip()

    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT id FROM coupon_templates WHERE id = ?", (tpl_id,)
        ).fetchone()
        if exists:
            return False, f"优惠券编号 {tpl_id} 已存在", None
        conn.execute(
            """INSERT INTO coupon_templates
               (id, name, coupon_type, min_spend, discount_value, max_discount, total_quota, claimed_count, expire_date, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 'ACTIVE')""",
            (tpl_id, name, ctype, min_spend, discount_value, max_discount, total_quota, expire_date),
        )
        conn.commit()
        return True, "促销优惠券发布成功", {"id": tpl_id, "name": name}
    finally:
        conn.close()


def _parse_quantity(raw_qty: Any) -> Tuple[bool, str, int]:
    """解析购买数量（存在轻微缺陷：小数输入会被 int(float(...)) 截断为整数而非报错）。"""
    if raw_qty is None or str(raw_qty).strip() == "":
        return False, "请输入购买数量", 0
    try:
        # 故意保留的轻微转换缺陷：未拦截小数输入（如 "1.5" 会被截断为 1）
        qty = int(float(str(raw_qty).strip()))
    except ValueError:
        return False, "购买数量必须为正整数", 0
    if qty <= 0:
        return False, "购买数量必须大于 0", 0
    return True, "", qty


def preview_or_create_order(
    user_id: int,
    product_id: str,
    raw_quantity: Any,
    user_coupon_id: Optional[str] = None,
    commit_order: bool = False,
) -> Tuple[bool, str, Optional[dict]]:
    ok_q, msg_q, qty = _parse_quantity(raw_quantity)
    if not ok_q:
        return False, msg_q, None

    conn = get_connection()
    try:
        prod = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if prod is None:
            return False, "所选商品不存在", None
        if qty > prod["stock"]:
            return False, f"库存不足，当前剩余库存为 {prod['stock']} 件", None

        original_amount = round(prod["price"] * qty, 2)
        coupon_obj: Optional[CouponInfo] = None

        if user_coupon_id:
            row = conn.execute(
                """
                SELECT uc.id, uc.status, ct.id AS template_id, ct.name, ct.coupon_type,
                       ct.min_spend, ct.discount_value, ct.max_discount, ct.expire_date
                FROM user_coupons uc
                JOIN coupon_templates ct ON uc.template_id = ct.id
                WHERE uc.id = ? AND uc.user_id = ?
                """,
                (user_coupon_id, user_id),
            ).fetchone()
            if row is None:
                return False, "所选优惠券不存在或不属于当前账号", None
            coupon_obj = CouponInfo(
                template_id=row["template_id"],
                name=row["name"],
                coupon_type=row["coupon_type"],
                min_spend=row["min_spend"],
                discount_value=row["discount_value"],
                max_discount=row["max_discount"],
                expire_date=row["expire_date"],
                status=row["status"],
            )

        try:
            calc = calculate_discount(
                original_amount=original_amount,
                coupon=coupon_obj,
                today=datetime.now().strftime("%Y-%m-%d"),
            )
        except ValueError as exc:
            return False, str(exc), None

        result = {
            "product_id": prod["id"],
            "product_name": prod["name"],
            "unit_price": prod["price"],
            "quantity": qty,
            "original_amount": calc.original_amount,
            "discount_amount": calc.discount_amount,
            "final_amount": calc.final_amount,
            "applied_coupon": calc.applied_coupon,
            "rule_version": calc.rule_version,
        }

        if commit_order:
            order_id = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(2).upper()}"
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """INSERT INTO orders
                   (id, user_id, product_id, quantity, original_amount, discount_amount, final_amount, user_coupon_id, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PAID', ?)""",
                (
                    order_id,
                    user_id,
                    prod["id"],
                    qty,
                    calc.original_amount,
                    calc.discount_amount,
                    calc.final_amount,
                    user_coupon_id or None,
                    now_str,
                ),
            )
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (qty, prod["id"]),
            )
            if user_coupon_id:
                conn.execute(
                    "UPDATE user_coupons SET status = 'USED', used_at = ? WHERE id = ?",
                    (now_str, user_coupon_id),
                )
            conn.commit()
            result["order_id"] = order_id
            result["created_at"] = now_str
            return True, f"下单成功，订单号：{order_id}", result

        return True, "优惠试算成功", result
    finally:
        conn.close()


def list_user_orders(user_id: int) -> List[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT o.*, p.name AS product_name
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.user_id = ?
            ORDER BY o.created_at DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
