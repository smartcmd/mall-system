"""优惠券促销计算引擎（已完成 Code Review 安全与单测加固）。"""
from __future__ import annotations

import os
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from app.models import CouponInfo, DiscountResult

PROMO_RULE_VERSION = "v1.0-official-promo-spec"  # 合并采用 PM-Bob 统一促销规则版本号
DEFAULT_ROUNDING_DIGITS = 2  # 财务结算统一保留两位小数（四舍五入）


def get_coupon_sign_secret() -> str:
    """从运行环境变量读取签名密钥，避免源码硬编码凭据。"""
    return os.getenv("MALL_COUPON_SIGN_SECRET", "")


def _round_money(value: Decimal) -> float:
    quant = Decimal("0.01") if DEFAULT_ROUNDING_DIGITS == 2 else Decimal("0.1")
    return float(value.quantize(quant, rounding=ROUND_HALF_UP))


def calculate_discount(
    original_amount: float,
    coupon: Optional[CouponInfo] = None,
    today: Optional[str] = None,
) -> DiscountResult:
    """根据订单原价与优惠券规则计算优惠金额与最终实付金额。"""
    if original_amount < 0:
        raise ValueError("订单原价不能为负数")

    orig = Decimal(str(original_amount))
    if coupon is None:
        return DiscountResult(
            original_amount=_round_money(orig),
            discount_amount=0.0,
            final_amount=_round_money(orig),
            applied_coupon=None,
            rule_version=PROMO_RULE_VERSION,
        )

    check_date = today or datetime.now().strftime("%Y-%m-%d")
    if coupon.status != "UNUSED":
        raise ValueError("该优惠券已使用或不可用")
    if coupon.expire_date < check_date:
        raise ValueError("该优惠券已过期，无法使用")

    min_spend = Decimal(str(coupon.min_spend))
    if orig < min_spend:
        raise ValueError(f"订单金额未满 ¥{coupon.min_spend:.2f}，暂不可使用该优惠券")

    if coupon.coupon_type == "FULL_REDUCTION":
        raw_discount = Decimal(str(coupon.discount_value))
    elif coupon.coupon_type == "PERCENT_DISCOUNT":
        rate = Decimal(str(coupon.discount_value))
        if rate <= 0 or rate >= 1:
            raise ValueError("折扣率必须在 (0, 1) 区间内")
        raw_discount = orig * (Decimal("1") - rate)
    else:
        raise ValueError(f"不支持的优惠券类型: {coupon.coupon_type}")

    max_cap = Decimal(str(coupon.max_discount))
    effective_discount = min(raw_discount, max_cap, orig)
    final_pay = orig - effective_discount

    return DiscountResult(
        original_amount=_round_money(orig),
        discount_amount=_round_money(effective_discount),
        final_amount=_round_money(final_pay),
        applied_coupon=coupon.name,
        rule_version=PROMO_RULE_VERSION,
    )
