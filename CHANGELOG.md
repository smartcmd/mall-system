# Changelog

## [1.0.0] - 2026-12-01
### Added
- 正式发布 `mall-system v1.0.0` 电商促销系统
- 新增优惠券满减（FULL_REDUCTION）与折扣（PERCENT_DISCOUNT）计算引擎
- 补充优惠券计算单元测试（`tests/test_coupon.py`，6/6 通过）
- 支持用户图形验证码登录、错误次数锁定、领券中心、订单优惠结算与促销管理后台

### Security
- 移除硬编码测试密钥，统一通过环境变量 `MALL_COUPON_SIGN_SECRET` 注入

## [0.1.0] - 2026-12-01
### Added
- 初始化项目骨架与基础数据库表结构
