"""SQLite 数据持久化与初始化种子数据模块。"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from app.config import DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path or DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None, reset: bool = False) -> None:
    target = db_path or DB_PATH
    if reset and target.exists():
        target.unlink()
    conn = get_connection(target)
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'member',
                display_name TEXT NOT NULL,
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS coupon_templates (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                coupon_type TEXT NOT NULL,
                min_spend REAL NOT NULL,
                discount_value REAL NOT NULL,
                max_discount REAL NOT NULL,
                total_quota INTEGER NOT NULL,
                claimed_count INTEGER NOT NULL DEFAULT 0,
                expire_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE'
            );

            CREATE TABLE IF NOT EXISTS user_coupons (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                template_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'UNUSED',
                claimed_at TEXT NOT NULL,
                used_at TEXT DEFAULT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (template_id) REFERENCES coupon_templates(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                original_amount REAL NOT NULL,
                discount_amount REAL NOT NULL,
                final_amount REAL NOT NULL,
                user_coupon_id TEXT DEFAULT NULL,
                status TEXT NOT NULL DEFAULT 'PAID',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );
            """
        )

        # 仅在空库时写入默认测试与演示种子数据
        if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO users (username, password, role, display_name) VALUES (?, ?, ?, ?)",
                [
                    ("wang", "123456h", "member", "普通会员王明"),
                    ("admin", "Admin123!", "admin", "促销管理员"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO products (id, name, category, price, stock) VALUES (?, ?, ?, ?, ?)",
                [
                    ("P001", "无线降噪耳机", "数码影音", 100.00, 10),
                    ("P002", "Type-C 快充数据线", "手机配件", 33.33, 50),
                    ("P003", "蓝牙静音鼠标", "电脑外设", 100.01, 15),
                    ("P004", "便携固态硬盘 1TB", "存储设备", 499.00, 5),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM coupon_templates").fetchone()[0] == 0:
            cur.executemany(
                """INSERT INTO coupon_templates
                   (id, name, coupon_type, min_spend, discount_value, max_discount, total_quota, claimed_count, expire_date, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("CPN-FULL100", "满100减20促销券", "FULL_REDUCTION", 100.00, 20.00, 20.00, 100, 2, "2027-12-31", "ACTIVE"),
                    ("CPN-DISC85", "满50享85折券（上限60元）", "PERCENT_DISCOUNT", 50.00, 0.85, 60.00, 100, 1, "2027-12-31", "ACTIVE"),
                    ("CPN-EXPIRED", "历史满50减10券（已过期）", "FULL_REDUCTION", 50.00, 10.00, 10.00, 50, 1, "2025-12-31", "ACTIVE"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM user_coupons").fetchone()[0] == 0:
            wang_id = cur.execute("SELECT id FROM users WHERE username='wang'").fetchone()[0]
            cur.executemany(
                """INSERT INTO user_coupons (id, user_id, template_id, status, claimed_at, used_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    ("UC-01", wang_id, "CPN-FULL100", "UNUSED", "2026-12-01 09:00:00", None),
                    ("UC-02", wang_id, "CPN-DISC85", "UNUSED", "2026-12-01 09:05:00", None),
                    ("UC-03", wang_id, "CPN-EXPIRED", "UNUSED", "2025-11-01 09:00:00", None),
                    ("UC-04", wang_id, "CPN-FULL100", "USED", "2026-11-20 10:00:00", "2026-11-21 15:30:00"),
                ],
            )

        conn.commit()
    finally:
        conn.close()
