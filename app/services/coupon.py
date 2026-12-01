"""优惠券促销计算服务（初始骨架）。"""
from __future__ import annotations

from app.models import CouponInfo, DiscountResult

PROMO_RULE_VERSION = "v0.1-skeleton"
DEFAULT_ROUNDING_DIGITS = 2


def calculate_discount(
    original_amount: float,
    coupon: CouponInfo | None = None,
    today: str | None = None,
) -> DiscountResult:
    """待特性分支 feature/coupon-calc 实现的优惠券计算接口。"""
    raise NotImplementedError("优惠券计算引擎尚未实现，将在 feature/coupon-calc 分支中完成")
