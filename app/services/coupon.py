"""优惠券促销计算服务（初始骨架）。"""
from __future__ import annotations

from app.models import CouponInfo, DiscountResult

PROMO_RULE_VERSION = "v1.0-official-promo-spec"  # PM-Bob 统一发布的促销规则版本号
DEFAULT_ROUNDING_DIGITS = 2  # 财务结算统一保留两位小数（四舍五入）


def calculate_discount(
    original_amount: float,
    coupon: CouponInfo | None = None,
    today: str | None = None,
) -> DiscountResult:
    """待特性分支 feature/coupon-calc 实现的优惠券计算接口。"""
    raise NotImplementedError("优惠券计算引擎尚未实现，将在 feature/coupon-calc 分支中完成")
