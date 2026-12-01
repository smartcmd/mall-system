# mall-system 电商促销系统

基于 FastAPI + SQLite 的电商促销与优惠券管理系统，支持用户登录认证、商品浏览、优惠券模板管理、领券核销以及订单满减/折扣计算。

## 分支架构规范（GitFlow）

- `main`：生产环境主干分支（受保护，禁止直接 Push）
- `develop`：团队日常集成开发分支（受保护，仅允许通过 Pull Request 合并）
- `feature/*`：特性开发分支（例如 `feature/coupon-calc`）
- `release/*`：预发布分支（例如 `release/v1.0.0`）

## 快速启动

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## 运行单元测试

```bash
pytest -v
```
