"""领域模型与请求/响应数据结构定义。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class CouponInfo:
    template_id: str
    name: str
    coupon_type: str  # FULL_REDUCTION | PERCENT_DISCOUNT
    min_spend: float
    discount_value: float
    max_discount: float
    expire_date: str
    status: str = "UNUSED"


@dataclass
class DiscountResult:
    original_amount: float
    discount_amount: float
    final_amount: float
    applied_coupon: Optional[str] = None
    rule_version: str = ""
