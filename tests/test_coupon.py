"""优惠券计算引擎单元测试套件。"""
import pytest

from app.models import CouponInfo
from app.services.coupon import calculate_discount, get_coupon_sign_secret


def _full_reduction_coupon(status: str = "UNUSED", expire_date: str = "2027-12-31") -> CouponInfo:
    return CouponInfo(
        template_id="CPN-FULL100",
        name="满100减20促销券",
        coupon_type="FULL_REDUCTION",
        min_spend=100.00,
        discount_value=20.00,
        max_discount=20.00,
        expire_date=expire_date,
        status=status,
    )


def _percent_coupon() -> CouponInfo:
    return CouponInfo(
        template_id="CPN-DISC85",
        name="满50享85折券（上限60元）",
        coupon_type="PERCENT_DISCOUNT",
        min_spend=50.00,
        discount_value=0.85,
        max_discount=60.00,
        expire_date="2027-12-31",
        status="UNUSED",
    )


def test_without_coupon():
    res = calculate_discount(88.50, None, today="2026-12-01")
    assert res.original_amount == 88.50
    assert res.discount_amount == 0.00
    assert res.final_amount == 88.50


def test_full_reduction_exact_threshold():
    res = calculate_discount(100.00, _full_reduction_coupon(), today="2026-12-01")
    assert res.discount_amount == 20.00
    assert res.final_amount == 80.00


def test_full_reduction_below_threshold():
    with pytest.raises(ValueError, match="未满"):
        calculate_discount(99.99, _full_reduction_coupon(), today="2026-12-01")


def test_percent_discount_with_cap():
    res_normal = calculate_discount(200.00, _percent_coupon(), today="2026-12-01")
    assert res_normal.discount_amount == 30.00
    assert res_normal.final_amount == 170.00

    res_capped = calculate_discount(500.00, _percent_coupon(), today="2026-12-01")
    assert res_capped.discount_amount == 60.00
    assert res_capped.final_amount == 440.00


def test_expired_and_used_coupon_rejected():
    with pytest.raises(ValueError, match="已过期"):
        calculate_discount(150.00, _full_reduction_coupon(expire_date="2025-12-31"), today="2026-12-01")
    with pytest.raises(ValueError, match="已使用"):
        calculate_discount(150.00, _full_reduction_coupon(status="USED"), today="2026-12-01")


def test_negative_amount_and_env_secret(monkeypatch):
    with pytest.raises(ValueError, match="负数"):
        calculate_discount(-10.0, None)
    monkeypatch.setenv("MALL_COUPON_SIGN_SECRET", "env-injected-secret")
    assert get_coupon_sign_secret() == "env-injected-secret"
